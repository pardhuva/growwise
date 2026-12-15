from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import Assessment, AssessmentQuestion, StudentAnswer
from app.models.catalog import Skill, Topic
from app.models.intelligence import (
    LearningEvidence,
    SkillProgressHistory,
    StudentSkillState,
)
from app.models.student_profile import StudentProfile
from app.services.catalog_service import get_resolved_skills_for_path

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


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def classify_proficiency_band(score_percentage: float | None) -> str:
    """Classify a numeric proficiency score into a Phase 3/4 band."""
    if score_percentage is None:
        return "untested"
    if score_percentage >= 85.0:
        return "strong"
    if score_percentage >= 70.0:
        return "moderate"
    if score_percentage >= 50.0:
        return "developing"
    return "needs_improvement"


def compute_freshness_status(
    last_assessed_at: datetime | None,
    now: datetime | None = None,
) -> str:
    """Compute evidence freshness dynamically at read time."""
    assessed = _ensure_utc(last_assessed_at)
    if assessed is None:
        return "untested"
    ref_now = _ensure_utc(now) or datetime.now(timezone.utc)
    age_days = max(0, (ref_now - assessed).days)
    if age_days <= 14:
        return "fresh"
    if age_days <= 30:
        return "aging"
    return "stale"


def compute_confidence(
    evidence_count: int,
    graded_questions_count: int,
    last_assessed_at: datetime | None,
    now: datetime | None = None,
) -> tuple[float, str]:
    """Compute deterministic freshness-adjusted confidence score (0.0-1.0) and level.

    This is the authoritative source of truth for current confidence served by
    APIs and consumed by future AI agents. The `confidence_score` and
    `confidence_level` columns persisted on `StudentSkillState` are write-time
    snapshots from the last update and intentionally do not trigger background
    cron recalculation as time passes.
    """
    if evidence_count <= 0 or graded_questions_count <= 0:
        return 0.0, "low"

    volume_factor = min(graded_questions_count / 6.0, 1.0)
    # Single-session cap: one quiz/assessment alone cannot reach high confidence.
    raw_confidence = min(volume_factor, 0.65) if evidence_count < 2 else volume_factor

    freshness = compute_freshness_status(last_assessed_at, now=now)
    recency_multiplier = {
        "fresh": 1.0,
        "aging": 0.85,
        "stale": 0.65,
        "untested": 0.0,
    }[freshness]

    score = round(raw_confidence * recency_multiplier, 2)
    if score >= 0.75:
        level = "high"
    elif score >= 0.40:
        level = "medium"
    else:
        level = "low"
    return score, level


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

    last_activity_at = (
        max(_ensure_utc(ev.recorded_at) for ev in all_events)
        if all_events
        else None
    )

    proficiency_events = [
        ev
        for ev in all_events
        if ev.affects_proficiency and ev.questions_total > 0 and ev.evidence_weight > 0
    ]

    if not proficiency_events:
        state.proficiency_score = None
        state.proficiency_band = "untested"
        state.confidence_score = 0.0
        state.confidence_level = "low"
        state.evidence_count = 0
        state.graded_questions_count = 0
        state.correct_questions_count = 0
        state.last_assessed_at = None
        state.last_activity_at = last_activity_at
        state.updated_at = ref_now
        db.flush()
        return state

    # Merge topic-level slices from the same session (source_type + source_id)
    sessions_map: dict[tuple, list[LearningEvidence]] = defaultdict(list)
    session_order: list[tuple] = []
    for ev in proficiency_events:
        key = (
            (ev.source_type, ev.source_id)
            if ev.source_id is not None
            else ("event", ev.id)
        )
        if key not in sessions_map:
            session_order.append(key)
        sessions_map[key].append(ev)

    session_summaries: list[tuple[float, float, int]] = []
    total_graded = 0
    total_correct = 0

    for key in session_order:
        ev_group = sessions_map[key]
        s_total = sum(ev.questions_total for ev in ev_group)
        s_correct = sum(ev.questions_correct for ev in ev_group)
        total_graded += s_total
        total_correct += s_correct

        if all(ev.score_percentage is not None for ev in ev_group):
            s_score = (
                sum((ev.score_percentage or 0.0) * ev.questions_total for ev in ev_group)
                / s_total
            )
        else:
            s_score = (s_correct / s_total) * 100.0

        s_weight = max(ev.evidence_weight for ev in ev_group)
        session_summaries.append((s_score, s_weight, s_total))

    num_sessions = len(session_summaries)
    weighted_sum = 0.0
    total_weight = 0.0
    for idx, (s_score, base_weight, s_total) in enumerate(session_summaries):
        steps_from_latest = (num_sessions - 1) - idx
        recency_factor = RECENCY_DECAY_FACTOR ** steps_from_latest
        volume_weight = min(s_total, 5)
        combined_weight = base_weight * volume_weight * recency_factor
        weighted_sum += s_score * combined_weight
        total_weight += combined_weight

    proficiency_score = round(weighted_sum / total_weight, 2)
    proficiency_band = classify_proficiency_band(proficiency_score)
    last_assessed_at = max(_ensure_utc(ev.recorded_at) for ev in proficiency_events)
    confidence_score, confidence_level = compute_confidence(
        evidence_count=num_sessions,
        graded_questions_count=total_graded,
        last_assessed_at=last_assessed_at,
        now=ref_now,
    )

    state.proficiency_score = proficiency_score
    state.proficiency_band = proficiency_band
    state.confidence_score = confidence_score
    state.confidence_level = confidence_level
    state.evidence_count = num_sessions
    state.graded_questions_count = total_graded
    state.correct_questions_count = total_correct
    state.last_assessed_at = last_assessed_at
    state.last_activity_at = last_activity_at
    state.updated_at = ref_now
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


def record_learning_evidence(
    db: Session,
    *,
    user_id: int,
    skill_id: int,
    topic_id: int | None,
    source_type: str,
    source_id: int | None = None,
    questions_total: int = 0,
    questions_correct: int = 0,
    score_percentage: float | None = None,
    affects_proficiency: bool | None = None,
    metadata_json: dict | None = None,
    recorded_at: datetime | None = None,
    summary_reason: str | None = None,
) -> StudentSkillState:
    """Record a single evidence event idempotently with count and constraint safety.

    - Proficiency-bearing events require `questions_total > 0` and
      `0 <= questions_correct <= questions_total`.
    - Non-proficiency-bearing events (`lesson_completed` or `affects_proficiency=False`)
      may have zero evaluated questions and only update `last_activity_at`.
    - Duplicate `(user_id, source_type, source_id, skill_id, topic_id)` events are
      ignored safely via pre-check and savepoint-guarded DB unique constraints.
    """
    if not source_type or not source_type.strip():
        raise InvalidEvidenceError("source_type must be a non-empty string.")
    if questions_total < 0:
        raise InvalidEvidenceError("questions_total must be greater than or equal to 0.")
    if questions_correct < 0 or questions_correct > questions_total:
        raise InvalidEvidenceError(
            "questions_correct must be between 0 and questions_total."
        )
    if score_percentage is not None and not (0.0 <= float(score_percentage) <= 100.0):
        raise InvalidEvidenceError("score_percentage must be between 0 and 100.")

    event_time = _ensure_utc(recorded_at) or datetime.now(timezone.utc)
    is_lesson = source_type == "lesson_completed"
    effective_affects = False if is_lesson else (
        True if affects_proficiency is None else bool(affects_proficiency)
    )

    if effective_affects:
        if questions_total <= 0:
            raise InvalidEvidenceError(
                "Proficiency-bearing evidence must have questions_total > 0."
            )
        base_weight = SOURCE_BASE_WEIGHTS.get(source_type, 0.5)
        computed_score = (
            round(float(score_percentage), 2)
            if score_percentage is not None
            else round((questions_correct / questions_total) * 100.0, 2)
        )
    else:
        base_weight = 0.0
        questions_total = 0
        questions_correct = 0
        computed_score = None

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
        affects_proficiency=effective_affects,
        evidence_weight=base_weight,
        questions_total=questions_total,
        questions_correct=questions_correct,
        score_percentage=computed_score,
        metadata_json=metadata_json,
        recorded_at=event_time,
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

    if effective_affects and updated_state.proficiency_score is not None:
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


def record_assessment_intelligence(db: Session, assessment: Assessment) -> bool:
    """Sync a submitted Phase 3 assessment into Phase 4 intelligence idempotently.

    Returns True if new evidence was recorded, False if already synced or not submitted.
    """
    if assessment.status != "submitted":
        return False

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

    questions = (
        db.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == assessment.id)
        .order_by(AssessmentQuestion.order_index)
        .all()
    )
    answers_by_aq = {
        ans.assessment_question_id: ans
        for ans in db.query(StudentAnswer)
        .filter(StudentAnswer.assessment_id == assessment.id)
        .all()
    }

    if not questions:
        return False

    recorded_at = _ensure_utc(assessment.submitted_at) or datetime.now(timezone.utc)

    # Aggregate into (skill_id, topic_id) slices for topic-level evidence
    topic_slices: dict[tuple[int, int], dict] = {}
    skill_totals: dict[int, list[int]] = defaultdict(lambda: [0, 0])

    for aq in questions:
        ans = answers_by_aq.get(aq.id)
        is_correct = bool(ans.is_correct) if ans is not None else False
        key = (aq.skill_id, aq.topic_id)
        if key not in topic_slices:
            topic_slices[key] = {
                "total": 0,
                "correct": 0,
                "difficulties": set(),
            }
        topic_slices[key]["total"] += 1
        if is_correct:
            topic_slices[key]["correct"] += 1
        topic_slices[key]["difficulties"].add(aq.difficulty)

        skill_totals[aq.skill_id][0] += 1
        if is_correct:
            skill_totals[aq.skill_id][1] += 1

    affected_skill_ids = sorted(skill_totals.keys())
    prior_states = {
        st.skill_id: st
        for st in db.query(StudentSkillState)
        .filter(
            StudentSkillState.user_id == assessment.user_id,
            StudentSkillState.skill_id.in_(affected_skill_ids),
        )
        .all()
    }

    for (skill_id, topic_id), slice_data in topic_slices.items():
        total_q = slice_data["total"]
        correct_q = slice_data["correct"]
        db.add(
            LearningEvidence(
                user_id=assessment.user_id,
                skill_id=skill_id,
                topic_id=topic_id,
                source_type="baseline_assessment",
                source_id=assessment.id,
                affects_proficiency=True,
                evidence_weight=SOURCE_BASE_WEIGHTS["baseline_assessment"],
                questions_total=total_q,
                questions_correct=correct_q,
                score_percentage=round((correct_q / total_q) * 100.0, 2),
                metadata_json={
                    "attempt_number": assessment.attempt_number,
                    "experience_level": assessment.experience_level,
                    "difficulties": sorted(slice_data["difficulties"]),
                },
                recorded_at=recorded_at,
            )
        )

    db.flush()

    for skill_id in affected_skill_ids:
        prior = prior_states.get(skill_id)
        previous_score = prior.proficiency_score if prior else None
        previous_band = prior.proficiency_band if prior else "untested"

        updated = recompute_student_skill_state(
            db,
            user_id=assessment.user_id,
            skill_id=skill_id,
            now=recorded_at,
        )

        s_total, s_correct = skill_totals[skill_id]
        if updated.proficiency_score is not None:
            existing_hist = (
                db.query(SkillProgressHistory.id)
                .filter(
                    SkillProgressHistory.user_id == assessment.user_id,
                    SkillProgressHistory.skill_id == skill_id,
                    SkillProgressHistory.source_type == "baseline_assessment",
                    SkillProgressHistory.source_id == assessment.id,
                )
                .first()
            )
            if existing_hist is None:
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
                            f"Baseline assessment #{assessment.attempt_number}: "
                            f"{s_correct}/{s_total} correct"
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
        .options(selectinload(LearningEvidence.topic))
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.skill_id.in_(skill_ids),
            LearningEvidence.affects_proficiency.is_(True),
            LearningEvidence.questions_total > 0,
            LearningEvidence.topic_id.is_not(None),
        )
        .order_by(LearningEvidence.recorded_at.asc(), LearningEvidence.id.asc())
        .all()
    )

    grouped: dict[tuple[int, int], list[LearningEvidence]] = defaultdict(list)
    for ev in events:
        if ev.topic_id is not None and ev.topic is not None:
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
                    "recorded_at": _ensure_utc(ev.recorded_at),
                }
            session_buckets[key]["total"] += ev.questions_total
            session_buckets[key]["correct"] += ev.questions_correct
            ev_time = _ensure_utc(ev.recorded_at)
            if ev_time and ev_time > session_buckets[key]["recorded_at"]:
                session_buckets[key]["recorded_at"] = ev_time

        session_stats = [session_buckets[k] for k in session_keys]
        total_q = sum(s["total"] for s in session_stats)
        correct_q = sum(s["correct"] for s in session_stats)
        incorrect_q = total_q - correct_q
        sessions_with_mistakes = sum(
            1 for s in session_stats if s["correct"] < s["total"]
        )
        multiple_mistakes_in_session = any(
            (s["total"] - s["correct"]) >= 2 for s in session_stats
        )
        repeated_mistakes = sessions_with_mistakes >= 2
        latest = session_stats[-1]
        latest_incorrect = latest["correct"] < latest["total"]
        needs_revision = (
            repeated_mistakes
            or multiple_mistakes_in_session
            or latest_incorrect
        )
        accuracy = round((correct_q / total_q) * 100.0, 2) if total_q > 0 else 0.0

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
                item["accuracy_percentage"],
                item["topic_name"],
            )
        )
    return by_skill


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

    conf_score, conf_level = compute_confidence(
        evidence_count=state.evidence_count,
        graded_questions_count=state.graded_questions_count,
        last_assessed_at=state.last_assessed_at,
        now=ref_now,
    )
    freshness = compute_freshness_status(state.last_assessed_at, now=ref_now)
    return {
        "skill_id": skill_id,
        "skill_slug": skill_slug,
        "skill_name": skill_name,
        "skill_scope": skill_scope,
        "proficiency_score": state.proficiency_score,
        "proficiency_band": state.proficiency_band,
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
        "untested": 4,
    }
    items.sort(
        key=lambda x: (
            band_order.get(x["proficiency_band"], 5),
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
        "untested_count": sum(1 for i in items if i["proficiency_band"] == "untested"),
    }
    return {"summary": summary, "skills": items}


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
        "progress_history": [
            {
                "id": h.id,
                "skill_id": h.skill_id,
                "skill_name": skill.name,
                "source_type": h.source_type,
                "source_id": h.source_id,
                "previous_score": h.previous_score,
                "new_score": h.new_score,
                "previous_band": h.previous_band,
                "new_band": h.new_band,
                "confidence_after": h.confidence_after,
                "summary_reason": h.summary_reason,
                "recorded_at": _ensure_utc(h.recorded_at),
            }
            for h in history_rows
        ],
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
        "history": [
            {
                "id": row.id,
                "skill_id": row.skill_id,
                "skill_name": row.skill.name,
                "source_type": row.source_type,
                "source_id": row.source_id,
                "previous_score": row.previous_score,
                "new_score": row.new_score,
                "previous_band": row.previous_band,
                "new_band": row.new_band,
                "confidence_after": row.confidence_after,
                "summary_reason": row.summary_reason,
                "recorded_at": _ensure_utc(row.recorded_at),
            }
            for row in rows
        ],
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
