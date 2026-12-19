from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import Assessment, AssessmentQuestion, StudentAnswer
from app.models.catalog import Question, Skill
from app.models.intelligence import (
    LearningEvidence,
    LearningEvidenceQuestion,
    SkillProgressHistory,
    StudentSkillState,
)
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.services.catalog_service import get_resolved_skills_for_path
from app.services.scoring import (
    DEFAULT_POLICY,
    INSUFFICIENT_EVIDENCE,
    classify_proficiency_band,
    compute_confidence,
    compute_evidence_units,
    compute_freshness_status,
    ensure_utc as _ensure_utc,
    has_band,
    is_provisional,
)

BASELINE_ASSESSMENT = "baseline_assessment"

SOURCE_BASE_WEIGHTS: dict[str, float] = {
    "baseline_assessment": 1.0,
    "practice_quiz": 0.8,
    "tutor_check": 0.5,
    "lesson_completed": 0.0,
}

RECENCY_DECAY_FACTOR = 0.80


class SkillNotFoundError(Exception):
    """Raised when a requested skill does not exist or is inactive."""


class InvalidEvidenceError(ValueError):
    """Raised when learning evidence violates count or proficiency invariants."""


@dataclass(frozen=True)
class AnsweredQuestion:
    """One answer reported by a tutor, practice or interview feature.

    `is_correct` is None when the question was left blank. Generated questions
    must be saved to the `questions` table before they can be reported here.
    """

    question_id: int
    is_correct: bool | None


@dataclass(frozen=True)
class GradedQuestion:
    """An assessment question with its outcome and whether it is new evidence."""

    skill_id: int
    topic_id: int
    question_id: int
    difficulty: str
    is_correct: bool | None
    is_repeat: bool
    counts_as_evidence: bool


def lock_student(db: Session, user_id: int) -> None:
    """Serialize evidence writes for one student (a no-op on SQLite).

    Callers that also lock an assessment must lock the student first, matching
    `create_assessment_for_user`, or the two can deadlock.
    """
    db.query(User.id).filter(User.id == user_id).with_for_update().first()


def revealed_question_ids(
    db: Session,
    *,
    user_id: int,
    question_ids: Sequence[int],
    before_assessment: Assessment | None = None,
) -> set[int]:
    """Return which questions the student has already seen the answer to.

    Submitting an assessment reveals every answer, including for questions left
    blank. Abandoned assessments reveal nothing. With `before_assessment`, only
    events earlier than that assessment are considered, so the result is the
    same at submission and whenever it is worked out again later.
    """
    from_assessments = (
        db.query(AssessmentQuestion.question_id)
        .join(Assessment, Assessment.id == AssessmentQuestion.assessment_id)
        .filter(
            Assessment.user_id == user_id,
            Assessment.status == "submitted",
            AssessmentQuestion.question_id.in_(question_ids),
        )
    )
    from_other_sources = (
        db.query(LearningEvidenceQuestion.question_id)
        .join(
            LearningEvidence,
            LearningEvidence.id == LearningEvidenceQuestion.evidence_id,
        )
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.source_type != BASELINE_ASSESSMENT,
            LearningEvidenceQuestion.question_id.in_(question_ids),
        )
    )
    if before_assessment is not None:
        submitted_at = _ensure_utc(before_assessment.submitted_at)
        from_assessments = from_assessments.filter(
            or_(
                Assessment.submitted_at < submitted_at,
                and_(
                    Assessment.submitted_at == submitted_at,
                    Assessment.id < before_assessment.id,
                ),
            )
        )
        from_other_sources = from_other_sources.filter(
            LearningEvidence.recorded_at < submitted_at
        )
    return {row[0] for row in from_assessments.union(from_other_sources)}


def grade_assessment_evidence(
    db: Session,
    assessment: Assessment,
) -> list[GradedQuestion]:
    """Decide which answers in a submitted assessment are proficiency evidence."""
    questions = (
        db.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == assessment.id)
        .order_by(AssessmentQuestion.order_index)
        .all()
    )
    answers = {
        answer.assessment_question_id: answer
        for answer in db.query(StudentAnswer).filter(
            StudentAnswer.assessment_id == assessment.id
        )
    }
    revealed = revealed_question_ids(
        db,
        user_id=assessment.user_id,
        question_ids=[q.question_id for q in questions],
        before_assessment=assessment,
    )

    graded: list[GradedQuestion] = []
    for q in questions:
        answer = answers.get(q.id)
        is_blank = answer is None or not (answer.submitted_answer or "").strip()
        graded.append(
            GradedQuestion(
                skill_id=q.skill_id,
                topic_id=q.topic_id,
                question_id=q.question_id,
                difficulty=q.difficulty,
                is_correct=None if is_blank else answer.is_correct,
                is_repeat=q.question_id in revealed,
                counts_as_evidence=not is_blank and q.question_id not in revealed,
            )
        )
    return graded


def _counted_difficulties(events: list[LearningEvidence]) -> list[str | None]:
    """List the difficulty of every counted question in these events.

    Evidence recorded before question references existed has unknown difficulty.
    """
    difficulties: list[str | None] = []
    for event in events:
        if event.questions:
            difficulties += [
                q.difficulty for q in event.questions if q.counts_as_evidence
            ]
        else:
            difficulties += [None] * event.questions_total
    return difficulties


def _state_evidence_units(state: StudentSkillState) -> float:
    """Return stored units, assuming the lowest weight for older states."""
    if state.evidence_units is not None:
        return state.evidence_units
    return compute_evidence_units([None] * state.graded_questions_count)


def _event_tally(event: LearningEvidence) -> tuple[int, int, int]:
    """Return `(counted, counted correct, mistakes)` for one event.

    Mistakes include repeated questions: getting the same question wrong again is
    a useful revision hint. Getting one right again is ignored.
    """
    if not event.questions:
        total = event.questions_total if event.affects_proficiency else 0
        correct = event.questions_correct if event.affects_proficiency else 0
        return total, correct, total - correct
    counted = [q for q in event.questions if q.counts_as_evidence]
    return (
        len(counted),
        sum(1 for q in counted if q.is_correct),
        sum(1 for q in event.questions if q.is_correct is False),
    )


@dataclass(frozen=True)
class EvidenceScore:
    """A skill's proficiency and confidence, calculated from evidence events."""

    proficiency_score: float
    proficiency_band: str
    confidence_score: float
    confidence_level: str
    session_count: int
    graded_count: int
    correct_count: int
    evidence_units: float
    last_assessed_at: datetime


def _score_evidence(
    events: Sequence[LearningEvidence],
    now: datetime,
) -> EvidenceScore | None:
    """Score one skill's evidence, or return None when nothing counts.

    Question references decide what counts when an event has them. Totals stored
    on the event are only used for older events without references.
    """
    proficiency_events = sorted(
        (ev for ev in events if ev.evidence_weight > 0 and _event_tally(ev)[0]),
        key=lambda ev: (_ensure_utc(ev.recorded_at), ev.id),
    )
    if not proficiency_events:
        return None

    # Merge topic-level slices from the same session (source_type + source_id)
    sessions: dict[tuple, list[LearningEvidence]] = defaultdict(list)
    for ev in proficiency_events:
        key = (
            (ev.source_type, ev.source_id)
            if ev.source_id is not None
            else ("event", ev.id)
        )
        sessions[key].append(ev)

    graded_count = 0
    correct_count = 0
    weighted_sum = 0.0
    total_weight = 0.0
    for idx, session_events in enumerate(sessions.values()):
        tallies = [_event_tally(ev) for ev in session_events]
        session_total = sum(total for total, _, _ in tallies)
        session_correct = sum(correct for _, correct, _ in tallies)
        graded_count += session_total
        correct_count += session_correct

        steps_from_latest = (len(sessions) - 1) - idx
        weight = (
            max(ev.evidence_weight for ev in session_events)
            * min(session_total, 5)
            * RECENCY_DECAY_FACTOR**steps_from_latest
        )
        weighted_sum += (session_correct / session_total) * 100.0 * weight
        total_weight += weight

    proficiency_score = round(weighted_sum / total_weight, 2)
    evidence_units = compute_evidence_units(_counted_difficulties(proficiency_events))
    last_assessed_at = _ensure_utc(proficiency_events[-1].recorded_at)
    confidence_score, confidence_level = compute_confidence(
        session_count=len(sessions),
        evidence_units=evidence_units,
        last_assessed_at=last_assessed_at,
        now=now,
    )
    return EvidenceScore(
        proficiency_score=proficiency_score,
        proficiency_band=classify_proficiency_band(
            proficiency_score, graded_count, evidence_units
        ),
        confidence_score=confidence_score,
        confidence_level=confidence_level,
        session_count=len(sessions),
        graded_count=graded_count,
        correct_count=correct_count,
        evidence_units=evidence_units,
        last_assessed_at=last_assessed_at,
    )


def _apply_score_to_state(
    state: StudentSkillState,
    all_events: list[LearningEvidence],
    ref_now: datetime,
) -> StudentSkillState:
    """Compute and apply `StudentSkillState` metrics from all `LearningEvidence`."""
    last_activity_at = (
        max(_ensure_utc(ev.recorded_at) for ev in all_events)
        if all_events
        else None
    )

    score = _score_evidence(all_events, ref_now)
    if score is None:
        state.proficiency_score = None
        state.proficiency_band = "untested"
        state.confidence_score = 0.0
        state.confidence_level = "low"
        state.evidence_count = 0
        state.graded_questions_count = 0
        state.correct_questions_count = 0
        state.evidence_units = 0.0
        state.last_assessed_at = None
        state.last_activity_at = last_activity_at
        state.updated_at = ref_now
        return state

    state.proficiency_score = score.proficiency_score
    state.proficiency_band = score.proficiency_band
    state.confidence_score = score.confidence_score
    state.confidence_level = score.confidence_level
    state.evidence_count = score.session_count
    state.graded_questions_count = score.graded_count
    state.correct_questions_count = score.correct_count
    state.evidence_units = score.evidence_units
    state.last_assessed_at = score.last_assessed_at
    state.last_activity_at = last_activity_at
    state.updated_at = ref_now
    return state


def recompute_student_skill_state(
    db: Session,
    user_id: int,
    skill_id: int,
    now: datetime | None = None,
) -> StudentSkillState:
    """Recompute and persist `StudentSkillState` from all `LearningEvidence`."""
    ref_now = _ensure_utc(now) or datetime.now(timezone.utc)

    all_events = (
        db.query(LearningEvidence)
        .options(selectinload(LearningEvidence.questions))
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.skill_id == skill_id,
        )
        .order_by(LearningEvidence.recorded_at.asc(), LearningEvidence.id.asc())
        .all()
    )

    state = (
        db.query(StudentSkillState)
        .filter(
            StudentSkillState.user_id == user_id,
            StudentSkillState.skill_id == skill_id,
        )
        .first()
    )
    if state is None:
        state = StudentSkillState(user_id=user_id, skill_id=skill_id)
        db.add(state)

    _apply_score_to_state(state, all_events, ref_now)
    db.flush()
    return state


def _find_existing_evidence(
    db: Session,
    *,
    user_id: int,
    skill_id: int,
    topic_id: int | None,
    source_type: str,
    source_id: int,
) -> LearningEvidence | None:
    query = db.query(LearningEvidence).filter(
        LearningEvidence.user_id == user_id,
        LearningEvidence.source_type == source_type,
        LearningEvidence.source_id == source_id,
        LearningEvidence.skill_id == skill_id,
    )
    if topic_id is None:
        query = query.filter(LearningEvidence.topic_id.is_(None))
    else:
        query = query.filter(LearningEvidence.topic_id == topic_id)
    return query.first()


def _get_or_create_skill_state(
    db: Session,
    *,
    user_id: int,
    skill_id: int,
    now: datetime,
) -> StudentSkillState:
    state = (
        db.query(StudentSkillState)
        .filter(
            StudentSkillState.user_id == user_id,
            StudentSkillState.skill_id == skill_id,
        )
        .first()
    )
    if state is not None:
        return state
    return recompute_student_skill_state(db, user_id=user_id, skill_id=skill_id, now=now)


def _grade_reported_answers(
    db: Session,
    *,
    user_id: int,
    skill_id: int,
    topic_id: int | None,
    answers: Sequence[AnsweredQuestion],
    affects_proficiency: bool,
) -> list[LearningEvidenceQuestion]:
    """Check reported answers against the question bank and mark which count."""
    question_ids = [answer.question_id for answer in answers]
    if len(set(question_ids)) != len(question_ids):
        raise InvalidEvidenceError("Each question may appear only once per event.")

    questions = {
        q.id: q for q in db.query(Question).filter(Question.id.in_(question_ids))
    }
    for question_id in question_ids:
        question = questions.get(question_id)
        if question is None:
            raise InvalidEvidenceError(f"Question {question_id} does not exist.")
        if question.skill_id != skill_id:
            raise InvalidEvidenceError(
                f"Question {question_id} does not belong to skill {skill_id}."
            )
        if topic_id is not None and question.topic_id != topic_id:
            raise InvalidEvidenceError(
                f"Question {question_id} does not belong to topic {topic_id}."
            )

    revealed = revealed_question_ids(db, user_id=user_id, question_ids=question_ids)
    return [
        LearningEvidenceQuestion(
            user_id=user_id,
            question_id=answer.question_id,
            difficulty=questions[answer.question_id].difficulty,
            is_correct=answer.is_correct,
            counts_as_evidence=(
                affects_proficiency
                and answer.is_correct is not None
                and answer.question_id not in revealed
            ),
        )
        for answer in answers
    ]


def record_learning_evidence(
    db: Session,
    *,
    user_id: int,
    skill_id: int,
    topic_id: int | None,
    source_type: str,
    source_id: int | None = None,
    answers: Sequence[AnsweredQuestion] = (),
    affects_proficiency: bool = True,
    metadata_json: dict | None = None,
    recorded_at: datetime | None = None,
    summary_reason: str | None = None,
) -> StudentSkillState:
    """Record a single evidence event idempotently.

    - Graded events must name their source and every question asked. Totals are
      derived here, so a caller cannot claim evidence it cannot identify.
    - Blank answers and questions whose answer was already revealed are stored
      for revision hints but never count towards proficiency or confidence.
    - Pass `affects_proficiency=False` to log answers whose grading is not
      trusted yet, such as unvalidated LLM grading.
    - `lesson_completed` events carry no answers and only update activity.
    - Repeating `(user_id, source_type, source_id, skill_id, topic_id)` is ignored.
    """
    if not source_type or not source_type.strip():
        raise InvalidEvidenceError("source_type must be a non-empty string.")
    if source_type == "lesson_completed":
        if answers:
            raise InvalidEvidenceError("lesson_completed events cannot have answers.")
        affects_proficiency = False
    if affects_proficiency and not answers:
        raise InvalidEvidenceError("Proficiency-bearing evidence must have answers.")
    if answers and source_id is None:
        raise InvalidEvidenceError("Graded evidence must have a source_id.")

    event_time = _ensure_utc(recorded_at) or datetime.now(timezone.utc)
    lock_student(db, user_id)

    if source_id is not None:
        existing = _find_existing_evidence(
            db,
            user_id=user_id,
            skill_id=skill_id,
            topic_id=topic_id,
            source_type=source_type,
            source_id=source_id,
        )
        if existing is not None:
            return _get_or_create_skill_state(
                db, user_id=user_id, skill_id=skill_id, now=event_time
            )

    evidence_questions = _grade_reported_answers(
        db,
        user_id=user_id,
        skill_id=skill_id,
        topic_id=topic_id,
        answers=answers,
        affects_proficiency=affects_proficiency,
    )
    counted = [q for q in evidence_questions if q.counts_as_evidence]
    questions_total = len(counted)
    questions_correct = sum(1 for q in counted if q.is_correct)

    prior_state = (
        db.query(StudentSkillState)
        .filter(
            StudentSkillState.user_id == user_id,
            StudentSkillState.skill_id == skill_id,
        )
        .first()
    )
    previous_score = prior_state.proficiency_score if prior_state else None
    previous_band = prior_state.proficiency_band if prior_state else "untested"

    evidence = LearningEvidence(
        user_id=user_id,
        skill_id=skill_id,
        topic_id=topic_id,
        source_type=source_type,
        source_id=source_id,
        affects_proficiency=bool(counted),
        evidence_weight=SOURCE_BASE_WEIGHTS.get(source_type, 0.5) if counted else 0.0,
        questions_total=questions_total,
        questions_correct=questions_correct,
        score_percentage=(
            round((questions_correct / questions_total) * 100.0, 2)
            if counted
            else None
        ),
        metadata_json=metadata_json,
        recorded_at=event_time,
        questions=evidence_questions,
    )
    try:
        with db.begin_nested():
            db.add(evidence)
            db.flush()
    except IntegrityError:
        return _get_or_create_skill_state(
            db, user_id=user_id, skill_id=skill_id, now=event_time
        )

    updated_state = recompute_student_skill_state(
        db,
        user_id=user_id,
        skill_id=skill_id,
        now=event_time,
    )

    if counted and updated_state.proficiency_score is not None:
        existing_history = None
        if source_id is not None:
            existing_history = (
                db.query(SkillProgressHistory.id)
                .filter(
                    SkillProgressHistory.user_id == user_id,
                    SkillProgressHistory.skill_id == skill_id,
                    SkillProgressHistory.source_type == source_type,
                    SkillProgressHistory.source_id == source_id,
                )
                .first()
            )
        if existing_history is None:
            reason = summary_reason or (
                f"{source_type.replace('_', ' ').title()}: "
                f"{questions_correct}/{questions_total} correct"
            )
            try:
                with db.begin_nested():
                    db.add(
                        SkillProgressHistory(
                            user_id=user_id,
                            skill_id=skill_id,
                            source_type=source_type,
                            source_id=source_id,
                            previous_score=previous_score,
                            new_score=updated_state.proficiency_score,
                            previous_band=previous_band,
                            new_band=updated_state.proficiency_band,
                            confidence_after=updated_state.confidence_score,
                            summary_reason=reason,
                            recorded_at=event_time,
                        )
                    )
                    db.flush()
            except IntegrityError:
                pass

    return updated_state


def record_assessment_intelligence(
    db: Session,
    assessment: Assessment,
    *,
    pregraded: list[GradedQuestion] | None = None,
) -> bool:
    """Sync a submitted Phase 3 assessment into Phase 4 intelligence idempotently.

    Returns True if new evidence was recorded, False if already synced or not submitted.
    """
    if assessment.status != "submitted":
        return False

    lock_student(db, assessment.user_id)
    already_recorded = (
        db.query(LearningEvidence.id)
        .filter(
            LearningEvidence.user_id == assessment.user_id,
            LearningEvidence.source_type == "baseline_assessment",
            LearningEvidence.source_id == assessment.id,
        )
        .first()
    )
    if already_recorded is not None:
        return False

    graded = (
        pregraded
        if pregraded is not None
        else grade_assessment_evidence(db, assessment)
    )
    if not graded:
        return False

    recorded_at = _ensure_utc(assessment.submitted_at) or datetime.now(timezone.utc)

    # Aggregate into (skill_id, topic_id) slices for topic-level evidence
    topic_slices: dict[tuple[int, int], list[GradedQuestion]] = defaultdict(list)
    for item in graded:
        topic_slices[(item.skill_id, item.topic_id)].append(item)

    assessment_name = (
        "Targeted assessment" if assessment.focus_label else "Baseline assessment"
    )
    affected_skill_ids = sorted({item.skill_id for item in graded})
    existing_states = {
        st.skill_id: st
        for st in db.query(StudentSkillState)
        .filter(
            StudentSkillState.user_id == assessment.user_id,
            StudentSkillState.skill_id.in_(affected_skill_ids),
        )
        .all()
    }
    prior_states = {
        skill_id: (st.proficiency_score, st.proficiency_band)
        for skill_id, st in existing_states.items()
    }

    for (skill_id, topic_id), items in topic_slices.items():
        counted = [item for item in items if item.counts_as_evidence]
        correct = sum(1 for item in counted if item.is_correct)
        db.add(
            LearningEvidence(
                user_id=assessment.user_id,
                skill_id=skill_id,
                topic_id=topic_id,
                source_type=BASELINE_ASSESSMENT,
                source_id=assessment.id,
                affects_proficiency=bool(counted),
                evidence_weight=(
                    SOURCE_BASE_WEIGHTS[BASELINE_ASSESSMENT] if counted else 0.0
                ),
                questions_total=len(counted),
                questions_correct=correct,
                score_percentage=(
                    round((correct / len(counted)) * 100.0, 2) if counted else None
                ),
                metadata_json={
                    "attempt_number": assessment.attempt_number,
                    "experience_level": assessment.experience_level,
                    "difficulties": sorted({item.difficulty for item in items}),
                },
                recorded_at=recorded_at,
                questions=[
                    LearningEvidenceQuestion(
                        user_id=assessment.user_id,
                        question_id=item.question_id,
                        difficulty=item.difficulty,
                        is_correct=item.is_correct,
                        counts_as_evidence=item.counts_as_evidence,
                    )
                    for item in items
                ],
            )
        )

    db.flush()

    events_by_skill: dict[int, list[LearningEvidence]] = defaultdict(list)
    for ev in (
        db.query(LearningEvidence)
        .options(selectinload(LearningEvidence.questions))
        .filter(
            LearningEvidence.user_id == assessment.user_id,
            LearningEvidence.skill_id.in_(affected_skill_ids),
        )
        .order_by(LearningEvidence.recorded_at.asc(), LearningEvidence.id.asc())
        .all()
    ):
        events_by_skill[ev.skill_id].append(ev)

    existing_history_skills = {
        row[0]
        for row in db.query(SkillProgressHistory.skill_id)
        .filter(
            SkillProgressHistory.user_id == assessment.user_id,
            SkillProgressHistory.source_type == "baseline_assessment",
            SkillProgressHistory.source_id == assessment.id,
            SkillProgressHistory.skill_id.in_(affected_skill_ids),
        )
        .all()
    }

    for skill_id in affected_skill_ids:
        previous_score, previous_band = prior_states.get(skill_id, (None, "untested"))
        state = existing_states.get(skill_id)
        if state is None:
            state = StudentSkillState(user_id=assessment.user_id, skill_id=skill_id)
            db.add(state)

        updated = _apply_score_to_state(state, events_by_skill[skill_id], recorded_at)

        counted = [
            item
            for item in graded
            if item.skill_id == skill_id and item.counts_as_evidence
        ]
        if (
            counted
            and updated.proficiency_score is not None
            and skill_id not in existing_history_skills
        ):
            s_correct = sum(1 for item in counted if item.is_correct)
            db.add(
                SkillProgressHistory(
                    user_id=assessment.user_id,
                    skill_id=skill_id,
                    source_type="baseline_assessment",
                    source_id=assessment.id,
                    previous_score=previous_score,
                    new_score=updated.proficiency_score,
                    previous_band=previous_band,
                    new_band=updated.proficiency_band,
                    confidence_after=updated.confidence_score,
                    summary_reason=(
                        f"{assessment_name} #{assessment.attempt_number}: "
                        f"{s_correct}/{len(counted)} correct"
                    ),
                    recorded_at=recorded_at,
                )
            )

    db.flush()
    return True


def backfill_intelligence_from_assessments(db: Session) -> int:
    """Idempotently populate Phase 4 intelligence from existing submitted assessments.

    Uses per-assessment savepoints (`db.begin_nested()`) so a duplicate or error
    on one assessment never rolls back earlier assessments. Callers manage the
    outer transaction boundary (`db.commit()`).
    """
    submitted_assessments = (
        db.query(Assessment)
        .filter(Assessment.status == "submitted")
        .order_by(Assessment.submitted_at.asc(), Assessment.id.asc())
        .all()
    )

    synced_count = 0
    for assessment in submitted_assessments:
        try:
            with db.begin_nested():
                was_synced = record_assessment_intelligence(db, assessment)
            if was_synced:
                synced_count += 1
        except IntegrityError:
            continue

    return synced_count


def _aggregate_topic_evidence(
    db: Session,
    user_id: int,
    skill_ids: list[int],
) -> dict[int, list[dict]]:
    """Aggregate topic-level evidence counts and distinct-session mistake flags per skill."""
    if not skill_ids:
        return {}

    events = (
        db.query(LearningEvidence)
        .options(
            selectinload(LearningEvidence.topic),
            selectinload(LearningEvidence.questions),
        )
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.skill_id.in_(skill_ids),
            LearningEvidence.topic_id.is_not(None),
        )
        .order_by(LearningEvidence.recorded_at.asc(), LearningEvidence.id.asc())
        .all()
    )

    grouped: dict[tuple[int, int], list[LearningEvidence]] = defaultdict(list)
    for ev in events:
        counted, _, mistakes = _event_tally(ev)
        if ev.topic is not None and (counted or mistakes):
            grouped[(ev.skill_id, ev.topic_id)].append(ev)

    by_skill: dict[int, list[dict]] = defaultdict(list)
    for (skill_id, topic_id), ev_list in grouped.items():
        topic = ev_list[0].topic
        session_buckets: dict[tuple, dict] = {}
        session_keys: list[tuple] = []

        for ev in ev_list:
            key = (
                (ev.source_type, ev.source_id)
                if ev.source_id is not None
                else ("event", ev.id)
            )
            if key not in session_buckets:
                session_keys.append(key)
                session_buckets[key] = {
                    "total": 0,
                    "correct": 0,
                    "mistakes": 0,
                    "recorded_at": _ensure_utc(ev.recorded_at),
                }
            counted, correct, mistakes = _event_tally(ev)
            session_buckets[key]["total"] += counted
            session_buckets[key]["correct"] += correct
            session_buckets[key]["mistakes"] += mistakes
            ev_time = _ensure_utc(ev.recorded_at)
            if ev_time and ev_time > session_buckets[key]["recorded_at"]:
                session_buckets[key]["recorded_at"] = ev_time

        session_stats = [session_buckets[k] for k in session_keys]
        total_q = sum(s["total"] for s in session_stats)
        correct_q = sum(s["correct"] for s in session_stats)
        incorrect_q = total_q - correct_q
        sessions_with_mistakes = sum(
            1 for s in session_stats if s["mistakes"] > 0
        )
        multiple_mistakes_in_session = any(
            s["mistakes"] >= 2 for s in session_stats
        )
        repeated_mistakes = sessions_with_mistakes >= 2
        latest = session_stats[-1]
        latest_incorrect = latest["mistakes"] > 0
        needs_revision = (
            repeated_mistakes
            or multiple_mistakes_in_session
            or latest_incorrect
        )
        accuracy = (
            round((correct_q / total_q) * 100.0, 2)
            if total_q >= DEFAULT_POLICY.min_questions_for_band
            else None
        )

        by_skill[skill_id].append(
            {
                "topic_id": topic_id,
                "topic_name": topic.name,
                "questions_total": total_q,
                "questions_correct": correct_q,
                "questions_incorrect": incorrect_q,
                "sessions_with_mistakes": sessions_with_mistakes,
                "multiple_mistakes_in_session": multiple_mistakes_in_session,
                "accuracy_percentage": accuracy,
                "repeated_mistakes": repeated_mistakes,
                "needs_revision": needs_revision,
                "last_practiced_at": latest["recorded_at"],
            }
        )

    for skill_id in by_skill:
        by_skill[skill_id].sort(
            key=lambda item: (
                not item["needs_revision"],
                (
                    item["questions_correct"] / item["questions_total"]
                    if item["questions_total"]
                    else 0.0
                ),
                item["topic_name"],
            )
        )
    return by_skill


def get_topics_needing_revision(
    db: Session, user_id: int, skill_ids: list[int]
) -> set[int]:
    """Return the ids of these skills' topics that recent mistakes point to."""
    return {
        topic["topic_id"]
        for topics in _aggregate_topic_evidence(db, user_id, skill_ids).values()
        for topic in topics
        if topic["needs_revision"]
    }


def _get_track_skills_for_user(
    db: Session,
    user_id: int,
) -> tuple[dict[int, str], list[dict]]:
    """Return `(scope_by_skill_id, ordered_track_skills)` from the user's profile or latest assessment."""
    profile = (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == user_id)
        .first()
    )
    path_id = profile.technology_path_id if profile else None

    if path_id is None:
        latest_assessment = (
            db.query(Assessment)
            .filter(
                Assessment.user_id == user_id,
                Assessment.status == "submitted",
                Assessment.technology_path_id.is_not(None),
            )
            .order_by(Assessment.submitted_at.desc(), Assessment.id.desc())
            .first()
        )
        if latest_assessment is not None:
            path_id = latest_assessment.technology_path_id

    if path_id is None:
        return {}, []

    try:
        _, _, common_skills, path_specific_skills = get_resolved_skills_for_path(
            db,
            path_id,
        )
    except Exception:
        return {}, []

    scope_map: dict[int, str] = {}
    ordered: list[dict] = []
    for s in common_skills + path_specific_skills:
        scope_map[s["id"]] = s["skill_scope"]
        ordered.append(s)
    return scope_map, ordered


def _visible_score(score: float | None, band: str) -> float | None:
    """Hide a percentage that too little evidence supports."""
    return score if has_band(band) else None


def _build_skill_snapshot(
    *,
    skill_id: int,
    skill_slug: str,
    skill_name: str,
    skill_scope: str | None,
    state: StudentSkillState | None,
    weak_topics: list[str],
    ref_now: datetime,
) -> dict:
    """Build API/agent skill snapshot with dynamic freshness-adjusted confidence."""
    if state is None or state.evidence_count == 0:
        return {
            "skill_id": skill_id,
            "skill_slug": skill_slug,
            "skill_name": skill_name,
            "skill_scope": skill_scope,
            "proficiency_score": None,
            "proficiency_band": "untested",
            "is_provisional": False,
            "confidence_score": 0.0,
            "confidence_level": "low",
            "freshness_status": "untested",
            "evidence_count": 0,
            "graded_questions_count": 0,
            "correct_questions_count": 0,
            "last_assessed_at": None,
            "last_activity_at": _ensure_utc(state.last_activity_at)
            if state
            else None,
            "weak_topics": weak_topics,
        }

    evidence_units = _state_evidence_units(state)
    band = classify_proficiency_band(
        state.proficiency_score, state.graded_questions_count, evidence_units
    )
    conf_score, conf_level = compute_confidence(
        session_count=state.evidence_count,
        evidence_units=evidence_units,
        last_assessed_at=state.last_assessed_at,
        now=ref_now,
    )
    freshness = compute_freshness_status(state.last_assessed_at, now=ref_now)
    return {
        "skill_id": skill_id,
        "skill_slug": skill_slug,
        "skill_name": skill_name,
        "skill_scope": skill_scope,
        "proficiency_score": _visible_score(state.proficiency_score, band),
        "proficiency_band": band,
        "is_provisional": is_provisional(band, evidence_units),
        "confidence_score": conf_score,
        "confidence_level": conf_level,
        "freshness_status": freshness,
        "evidence_count": state.evidence_count,
        "graded_questions_count": state.graded_questions_count,
        "correct_questions_count": state.correct_questions_count,
        "last_assessed_at": _ensure_utc(state.last_assessed_at),
        "last_activity_at": _ensure_utc(state.last_activity_at),
        "weak_topics": weak_topics,
    }


def get_skill_snapshots(
    db: Session,
    user_id: int,
    skill_ids: Collection[int],
    now: datetime | None = None,
) -> dict[int, dict]:
    """Return the student's current standing in each given skill, by skill id."""
    ref_now = _ensure_utc(now) or datetime.now(timezone.utc)
    states = {
        state.skill_id: state
        for state in db.query(StudentSkillState).filter(
            StudentSkillState.user_id == user_id,
            StudentSkillState.skill_id.in_(skill_ids),
        )
    }
    return {
        skill.id: _build_skill_snapshot(
            skill_id=skill.id,
            skill_slug=skill.slug,
            skill_name=skill.name,
            skill_scope=None,
            state=states.get(skill.id),
            weak_topics=[],
            ref_now=ref_now,
        )
        for skill in db.query(Skill).filter(Skill.id.in_(skill_ids))
    }


def get_student_skills_intelligence(
    db: Session,
    user_id: int,
    now: datetime | None = None,
) -> dict:
    """Return full skill intelligence overview for the authenticated student."""
    ref_now = _ensure_utc(now) or datetime.now(timezone.utc)

    states = (
        db.query(StudentSkillState)
        .options(selectinload(StudentSkillState.skill))
        .filter(StudentSkillState.user_id == user_id)
        .all()
    )
    states_by_skill_id = {st.skill_id: st for st in states}

    scope_map, track_skills = _get_track_skills_for_user(db, user_id)

    all_skill_ids = sorted(
        set(states_by_skill_id.keys()) | {s["id"] for s in track_skills}
    )
    topic_map = _aggregate_topic_evidence(db, user_id, all_skill_ids)

    items: list[dict] = []
    seen_skill_ids: set[int] = set()

    for skill_dict in track_skills:
        sid = skill_dict["id"]
        seen_skill_ids.add(sid)
        weak_topics = [t["topic_name"] for t in topic_map.get(sid, []) if t["needs_revision"]]
        items.append(
            _build_skill_snapshot(
                skill_id=sid,
                skill_slug=skill_dict["slug"],
                skill_name=skill_dict["name"],
                skill_scope=scope_map.get(sid),
                state=states_by_skill_id.get(sid),
                weak_topics=weak_topics,
                ref_now=ref_now,
            )
        )

    for sid, st in states_by_skill_id.items():
        if sid not in seen_skill_ids:
            weak_topics = [t["topic_name"] for t in topic_map.get(sid, []) if t["needs_revision"]]
            items.append(
                _build_skill_snapshot(
                    skill_id=sid,
                    skill_slug=st.skill.slug,
                    skill_name=st.skill.name,
                    skill_scope=scope_map.get(sid),
                    state=st,
                    weak_topics=weak_topics,
                    ref_now=ref_now,
                )
            )

    band_order = {
        "needs_improvement": 0,
        "developing": 1,
        "moderate": 2,
        "strong": 3,
        INSUFFICIENT_EVIDENCE: 4,
        "untested": 5,
    }
    items.sort(
        key=lambda x: (
            band_order.get(x["proficiency_band"], 6),
            x["proficiency_score"] if x["proficiency_score"] is not None else 999.0,
            x["skill_name"],
        )
    )

    summary = {
        "total_skills": len(items),
        "strong_count": sum(1 for i in items if i["proficiency_band"] == "strong"),
        "moderate_count": sum(1 for i in items if i["proficiency_band"] == "moderate"),
        "developing_count": sum(1 for i in items if i["proficiency_band"] == "developing"),
        "needs_improvement_count": sum(
            1 for i in items if i["proficiency_band"] == "needs_improvement"
        ),
        "insufficient_evidence_count": sum(
            1 for i in items if i["proficiency_band"] == INSUFFICIENT_EVIDENCE
        ),
        "untested_count": sum(1 for i in items if i["proficiency_band"] == "untested"),
    }
    return {"summary": summary, "skills": items}


def _serialize_history(
    db: Session,
    user_id: int,
    rows: Sequence[SkillProgressHistory],
) -> list[dict]:
    """Describe progress entries under the current rules.

    Stored entries keep the values of their time, including bands the current
    rules would not give. Each is replayed from the evidence recorded up to it,
    and entries that added no new evidence are left out. An entry whose evidence
    is missing is shown as stored.
    """
    events_by_skill: dict[int, list[LearningEvidence]] = defaultdict(list)
    for ev in (
        db.query(LearningEvidence)
        .options(selectinload(LearningEvidence.questions))
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.skill_id.in_({row.skill_id for row in rows}),
        )
        .order_by(LearningEvidence.id)
    ):
        events_by_skill[ev.skill_id].append(ev)

    history: list[dict] = []
    for row in rows:
        previous_score, previous_band = row.previous_score, row.previous_band
        new_score, new_band = row.new_score, row.new_band
        confidence_after = row.confidence_after

        events = events_by_skill[row.skill_id]
        source_events = [
            ev
            for ev in events
            if (ev.source_type, ev.source_id) == (row.source_type, row.source_id)
        ]
        if source_events:
            if not any(_event_tally(ev)[0] for ev in source_events):
                continue
            first_id, last_id = source_events[0].id, source_events[-1].id
            recorded_at = _ensure_utc(row.recorded_at)
            before = _score_evidence(
                [ev for ev in events if ev.id < first_id], recorded_at
            )
            after = _score_evidence(
                [ev for ev in events if ev.id <= last_id], recorded_at
            )
            previous_score = before.proficiency_score if before else None
            previous_band = before.proficiency_band if before else "untested"
            if after is not None:
                new_score, new_band = after.proficiency_score, after.proficiency_band
                confidence_after = after.confidence_score

        history.append(
            {
                "id": row.id,
                "skill_id": row.skill_id,
                "skill_name": row.skill.name,
                "source_type": row.source_type,
                "source_id": row.source_id,
                "previous_score": _visible_score(previous_score, previous_band),
                "new_score": _visible_score(new_score, new_band),
                "previous_band": previous_band,
                "new_band": new_band,
                "confidence_after": confidence_after,
                "summary_reason": row.summary_reason,
                "recorded_at": _ensure_utc(row.recorded_at),
            }
        )
    return history


def get_student_skill_detail(
    db: Session,
    user_id: int,
    skill_id: int,
    now: datetime | None = None,
) -> dict:
    """Return detailed intelligence, topic breakdown, evidence, and history for one skill."""
    ref_now = _ensure_utc(now) or datetime.now(timezone.utc)

    skill = (
        db.query(Skill)
        .filter(Skill.id == skill_id, Skill.is_active.is_(True))
        .first()
    )
    if skill is None:
        raise SkillNotFoundError("Skill not found.")

    state = (
        db.query(StudentSkillState)
        .filter(
            StudentSkillState.user_id == user_id,
            StudentSkillState.skill_id == skill_id,
        )
        .first()
    )
    scope_map, _ = _get_track_skills_for_user(db, user_id)
    topic_breakdown = _aggregate_topic_evidence(db, user_id, [skill_id]).get(
        skill_id, []
    )
    weak_topics = [t["topic_name"] for t in topic_breakdown if t["needs_revision"]]

    skill_summary = _build_skill_snapshot(
        skill_id=skill.id,
        skill_slug=skill.slug,
        skill_name=skill.name,
        skill_scope=scope_map.get(skill.id),
        state=state,
        weak_topics=weak_topics,
        ref_now=ref_now,
    )

    evidence_rows = (
        db.query(LearningEvidence)
        .options(selectinload(LearningEvidence.topic))
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.skill_id == skill_id,
        )
        .order_by(LearningEvidence.recorded_at.desc(), LearningEvidence.id.desc())
        .all()
    )

    history_rows = (
        db.query(SkillProgressHistory)
        .filter(
            SkillProgressHistory.user_id == user_id,
            SkillProgressHistory.skill_id == skill_id,
        )
        .order_by(
            SkillProgressHistory.recorded_at.desc(),
            SkillProgressHistory.id.desc(),
        )
        .all()
    )

    return {
        "skill": skill_summary,
        "topic_evidence": topic_breakdown,
        "recent_evidence": [
            {
                "id": ev.id,
                "topic_id": ev.topic_id,
                "topic_name": ev.topic.name if ev.topic else None,
                "source_type": ev.source_type,
                "source_id": ev.source_id,
                "affects_proficiency": ev.affects_proficiency,
                "questions_total": ev.questions_total,
                "questions_correct": ev.questions_correct,
                "score_percentage": ev.score_percentage,
                "recorded_at": _ensure_utc(ev.recorded_at),
            }
            for ev in evidence_rows
        ],
        "progress_history": _serialize_history(db, user_id, history_rows),
    }


def get_student_progress_history(
    db: Session,
    user_id: int,
    skill_id: int | None = None,
    now: datetime | None = None,
) -> dict:
    """Return skill intelligence summary plus chronological progress history."""
    if skill_id is not None:
        skill = (
            db.query(Skill)
            .filter(Skill.id == skill_id, Skill.is_active.is_(True))
            .first()
        )
        if skill is None:
            raise SkillNotFoundError("Skill not found.")

    overview = get_student_skills_intelligence(db, user_id, now=now)

    query = (
        db.query(SkillProgressHistory)
        .options(selectinload(SkillProgressHistory.skill))
        .filter(SkillProgressHistory.user_id == user_id)
    )
    if skill_id is not None:
        query = query.filter(SkillProgressHistory.skill_id == skill_id)

    rows = query.order_by(
        SkillProgressHistory.recorded_at.desc(),
        SkillProgressHistory.id.desc(),
    ).all()

    return {
        "summary": overview["summary"],
        "history": _serialize_history(db, user_id, rows),
    }


def get_revision_recommendations(
    db: Session,
    user_id: int,
    now: datetime | None = None,
) -> list[dict]:
    """Build deterministic prioritized revision recommendations."""
    overview = get_student_skills_intelligence(db, user_id, now=now)
    skills = overview["skills"]
    topic_map = _aggregate_topic_evidence(
        db,
        user_id,
        [s["skill_id"] for s in skills],
    )

    recommendations: list[dict] = []

    for s in skills:
        band = s["proficiency_band"]
        freshness = s["freshness_status"]
        topics = topic_map.get(s["skill_id"], [])
        repeated_topics = [t["topic_name"] for t in topics if t["repeated_mistakes"]]
        multi_mistake_topics = [
            t["topic_name"]
            for t in topics
            if t["multiple_mistakes_in_session"] and not t["repeated_mistakes"]
        ]
        revision_topics = [t["topic_name"] for t in topics if t["needs_revision"]]

        priority_rank: int | None = None
        priority_level: str | None = None
        reasons: list[str] = []

        if band == "needs_improvement":
            priority_rank = 1
            priority_level = "high"
            reasons.append(f"Proficiency is {s['proficiency_score']}% (<50%).")
        elif band == "developing":
            priority_rank = 2
            priority_level = "high" if (repeated_topics or multi_mistake_topics) else "medium"
            reasons.append(f"Developing proficiency ({s['proficiency_score']}%).")
        elif repeated_topics or multi_mistake_topics:
            priority_rank = 2
            priority_level = "medium"
            if repeated_topics:
                reasons.append("Repeated mistakes detected across sessions.")
            else:
                reasons.append("Multiple mistakes detected in a single session.")
        elif band == INSUFFICIENT_EVIDENCE:
            # A known mistake is more useful to act on than an untested skill.
            priority_rank = 3 if revision_topics else 4
            priority_level = "medium"
            reasons.append(
                f"Not enough evidence yet: {s['correct_questions_count']} of "
                f"{s['graded_questions_count']} correct, and at least "
                f"{DEFAULT_POLICY.min_questions_for_band} different questions "
                "are needed."
            )
        elif freshness == "stale":
            priority_rank = 3
            priority_level = "medium"
            reasons.append("Assessment evidence is stale (>30 days old).")
        elif band == "untested":
            priority_rank = 4
            priority_level = "medium"
            reasons.append("Track skill has not been assessed yet.")
        elif band == "moderate" and (s["confidence_level"] == "low" or revision_topics):
            priority_rank = 5
            priority_level = "low"
            if revision_topics:
                reasons.append("Recent topic-level mistakes need reinforcement.")
            else:
                reasons.append("Low confidence; practice more questions to solidify.")

        if priority_rank is None:
            continue

        if repeated_topics:
            reasons.append(f"Repeated mistakes in: {', '.join(repeated_topics)}.")
        elif multi_mistake_topics:
            reasons.append(
                f"Multiple mistakes in one session for: {', '.join(multi_mistake_topics)}."
            )
        elif revision_topics:
            reasons.append(f"Focus topics: {', '.join(revision_topics[:3])}.")

        recommendations.append(
            {
                "skill_id": s["skill_id"],
                "skill_name": s["skill_name"],
                "proficiency_band": band,
                "proficiency_score": s["proficiency_score"],
                "confidence_level": s["confidence_level"],
                "freshness_status": freshness,
                "priority_level": priority_level,
                "priority_rank": priority_rank,
                "focus_topics": revision_topics,
                "reason": " ".join(reasons),
            }
        )

    recommendations.sort(
        key=lambda r: (
            r["priority_rank"],
            r["proficiency_score"] if r["proficiency_score"] is not None else 999.0,
            r["skill_name"],
        )
    )

    for rec in recommendations:
        rec.pop("priority_rank", None)

    return recommendations
