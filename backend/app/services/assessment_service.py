from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import zip_longest
import logging
import random

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Query, Session, selectinload

from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    SkillAssessmentResult,
    StudentAnswer,
)
from app.models.catalog import Question
from app.models.student_profile import StudentProfile
from app.schemas.assessment import (
    AssessmentAnswersRequest,
    AssessmentCreateRequest,
    AssessmentSelectionRequest,
    AssessmentSubmitRequest,
    DraftAnswersRequest,
)
from app.services.catalog_service import (
    get_resolved_skills_for_path,
    validate_field_and_path,
)
from app.services.intelligence_service import (
    GradedQuestion,
    grade_assessment_evidence,
    lock_student,
    record_assessment_intelligence,
    revealed_question_ids,
)
from app.services.scoring import (
    INSUFFICIENT_EVIDENCE,
    UNTESTED,
    classify_proficiency_band,
    compute_evidence_units,
    has_band,
    is_provisional,
)

logger = logging.getLogger(__name__)

DIFFICULTY_ORDER_BY_LEVEL: dict[str, list[str]] = {
    "beginner": ["beginner", "intermediate", "advanced"],
    "intermediate": ["intermediate", "beginner", "advanced"],
    "advanced": ["advanced", "intermediate", "beginner"],
}

DIFFICULTY_TARGET_WEIGHTS: dict[str, dict[str, float]] = {
    "beginner": {"beginner": 0.60, "intermediate": 0.30, "advanced": 0.10},
    "intermediate": {"beginner": 0.30, "intermediate": 0.50, "advanced": 0.20},
    "advanced": {"beginner": 0.10, "intermediate": 0.40, "advanced": 0.50},
}


class AssessmentInProgressError(Exception):
    """Raised when an assessment for the track is already in progress."""


class NoQuestionsAvailableError(Exception):
    """Raised when the question bank has no questions for the selected track."""


class AssessmentNotFoundError(Exception):
    """Raised when an assessment does not exist or belongs to another user."""


class AssessmentAlreadySubmittedError(Exception):
    """Raised when attempting to submit or view results in an invalid state."""


class InvalidAnswerPayloadError(Exception):
    """Raised when submitted question IDs do not belong to the assessment."""


def _normalize_experience_level(
    requested_level: str | None,
    profile: StudentProfile | None,
) -> str:
    candidate = requested_level or (profile.experience_level if profile else None)
    if candidate:
        normalized = candidate.strip().lower()
        if normalized in DIFFICULTY_ORDER_BY_LEVEL:
            return normalized
    return "beginner"


def resolve_experience_level(
    db: Session,
    user_id: int,
    requested_level: str | None,
) -> str:
    """Use the requested level, else the profile's, else beginner."""
    profile = (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == user_id)
        .first()
    )
    return _normalize_experience_level(requested_level, profile)


@dataclass(frozen=True)
class EvidenceSummary:
    """What one assessment shows about proficiency, separate from its score."""

    question_count: int
    correct_count: int
    score_percentage: float | None
    band: str
    provisional: bool

    @property
    def is_gap(self) -> bool:
        return self.band in {"needs_improvement", "developing"}


def _summarize_evidence(graded: list[GradedQuestion]) -> EvidenceSummary:
    """Classify using only new, answered questions, as the skill profile does."""
    counted = [item for item in graded if item.counts_as_evidence]
    correct = sum(1 for item in counted if item.is_correct)
    units = compute_evidence_units(item.difficulty for item in counted)
    score = round((correct / len(counted)) * 100.0, 2) if counted else None
    band = classify_proficiency_band(score, len(counted), units)
    return EvidenceSummary(
        question_count=len(counted),
        correct_count=correct,
        score_percentage=score if has_band(band) else None,
        band=INSUFFICIENT_EVIDENCE if band == UNTESTED else band,
        provisional=is_provisional(band, units),
    )


def _summarize_evidence_by_skill(
    graded: list[GradedQuestion],
) -> dict[int, EvidenceSummary]:
    by_skill: dict[int, list[GradedQuestion]] = defaultdict(list)
    for item in graded:
        by_skill[item.skill_id].append(item)
    return {
        skill_id: _summarize_evidence(items) for skill_id, items in by_skill.items()
    }


def _interleave_skills(
    common_skills: list[dict],
    path_specific_skills: list[dict],
) -> list[dict]:
    """Interleave common and path-specific skills so small assessments cover both."""
    interleaved: list[dict] = []
    for common_skill, path_skill in zip_longest(common_skills, path_specific_skills):
        if common_skill is not None:
            interleaved.append(common_skill)
        if path_skill is not None:
            interleaved.append(path_skill)
    return interleaved


def _compute_difficulty_quotas(
    experience_level: str,
    final_target: int,
) -> dict[str, int]:
    """Compute integer difficulty quotas summing to `final_target` using largest remainder."""
    weights = DIFFICULTY_TARGET_WEIGHTS[experience_level]
    preferred_order = DIFFICULTY_ORDER_BY_LEVEL[experience_level]

    exact = {diff: final_target * weights[diff] for diff in preferred_order}
    quotas = {diff: int(exact[diff]) for diff in preferred_order}
    remainder = final_target - sum(quotas.values())

    if remainder > 0:
        ranked = sorted(
            preferred_order,
            key=lambda diff: (exact[diff] - quotas[diff], weights[diff]),
            reverse=True,
        )
        for diff in ranked[:remainder]:
            quotas[diff] += 1

    return quotas


def _build_spread_difficulty_schedule(
    quotas: dict[str, int],
    preferred_order: list[str],
    final_target: int,
) -> list[str]:
    """Spread target difficulties evenly across all question slots.

    Prevents exhausting easy questions on the earliest skills in the list.
    """
    remaining = dict(quotas)
    schedule: list[str] = []
    for _ in range(final_target):
        chosen = max(
            preferred_order,
            key=lambda diff: (remaining[diff], -preferred_order.index(diff)),
        )
        schedule.append(chosen)
        remaining[chosen] -= 1
    return schedule


def select_questions(
    resolved_skills: list[dict],
    questions_by_skill: dict[int, list[Question]],
    experience_level: str,
    target_count: int,
    seen_question_ids: set[int],
) -> list[tuple[Question, str]]:
    """Select balanced questions, preferring ones the student has not seen.

    1. Every skill gets one question: unseen if it has any left, else a repeat.
    2. Extra places go to unseen questions, taking skills in turn.
    3. Repeats fill what is left once the whole track has no unseen questions.

    Skills the student has seen least of come first, so assessments too short to
    cover every skill reach the rest next time. Difficulty targets are spread
    across the assessment, but an unseen question at another difficulty is
    preferred to a repeat at the target one.
    """
    skills = [s for s in resolved_skills if questions_by_skill.get(s["id"])]
    final_target = min(
        target_count, sum(len(questions_by_skill[s["id"]]) for s in skills)
    )
    if not final_target:
        return []

    preferred_order = DIFFICULTY_ORDER_BY_LEVEL[experience_level]
    difficulty_remaining = _compute_difficulty_quotas(experience_level, final_target)
    difficulty_schedule = _build_spread_difficulty_schedule(
        difficulty_remaining,
        preferred_order,
        final_target,
    )

    unseen: dict[int, list[Question]] = {}
    seen: dict[int, list[Question]] = {}
    for skill in skills:
        questions = sorted(questions_by_skill[skill["id"]], key=lambda q: q.id)
        unseen[skill["id"]] = [q for q in questions if q.id not in seen_question_ids]
        seen[skill["id"]] = [q for q in questions if q.id in seen_question_ids]

    # The sort is stable, so ties keep the interleaved common/path order.
    skills.sort(key=lambda s: (not unseen[s["id"]], len(seen[s["id"]])))

    selected: list[tuple[Question, str]] = []

    def take_from(pool: dict[int, list[Question]], skill: dict) -> bool:
        """Move one question from a skill's pool into the assessment."""
        candidates = pool[skill["id"]]
        if not candidates or len(selected) == final_target:
            return False
        target = difficulty_schedule[len(selected)]
        # Fallback: difficulties with open quota first, then experience order.
        question = min(
            candidates,
            key=lambda q: (
                q.difficulty != target,
                difficulty_remaining[q.difficulty] <= 0,
                preferred_order.index(q.difficulty),
                q.id,
            ),
        )
        if question.difficulty != target:
            logger.debug(
                "Difficulty fallback for skill_id=%s: requested=%s selected=%s",
                skill["id"],
                target,
                question.difficulty,
            )
        candidates.remove(question)
        difficulty_remaining[question.difficulty] -= 1
        selected.append((question, skill["skill_scope"]))
        return True

    for skill in skills:
        if not take_from(unseen, skill):
            take_from(seen, skill)
    for pool in (unseen, seen):
        # The list makes every skill take its turn before checking for progress.
        while any([take_from(pool, skill) for skill in skills]):
            pass

    return selected


def _is_answer_correct(
    question_type: str,
    submitted_answer: str | None,
    correct_answer: str,
    accepted_answers: list[str] | None,
) -> bool:
    if submitted_answer is None:
        return False
    cleaned_submitted = submitted_answer.strip().lower()
    if not cleaned_submitted:
        return False

    valid_answers = {correct_answer.strip().lower()}
    if question_type == "objective" and accepted_answers:
        for alt in accepted_answers:
            if isinstance(alt, str) and alt.strip():
                valid_answers.add(alt.strip().lower())

    return cleaned_submitted in valid_answers


@dataclass(frozen=True)
class QuestionSelection:
    """Questions chosen for one student, as `(question, skill_scope)` pairs."""

    experience_level: str
    targeted_skills: list[dict]
    questions: list[tuple[Question, str]]
    seen_question_ids: set[int]


def _choose_questions(
    db: Session,
    user_id: int,
    payload: AssessmentSelectionRequest,
) -> QuestionSelection:
    """Choose an assessment's questions without saving anything."""
    experience_level = resolve_experience_level(
        db, user_id, payload.experience_level
    )

    _, _, common_skills, path_specific_skills = get_resolved_skills_for_path(
        db,
        payload.technology_path_id,
    )
    resolved_skills = _interleave_skills(common_skills, path_specific_skills)
    if not resolved_skills:
        raise NoQuestionsAvailableError(
            "No skills are mapped to the selected career track."
        )

    active_questions = (
        db.query(Question)
        .filter(
            Question.skill_id.in_([skill["id"] for skill in resolved_skills]),
            Question.is_active.is_(True),
            Question.difficulty.in_(DIFFICULTY_ORDER_BY_LEVEL[experience_level]),
        )
        .order_by(Question.id)
        .all()
    )
    questions_by_skill: dict[int, list[Question]] = defaultdict(list)
    for question in active_questions:
        questions_by_skill[question.skill_id].append(question)

    seen_question_ids = revealed_question_ids(
        db,
        user_id=user_id,
        question_ids=[question.id for question in active_questions],
    )
    chosen = select_questions(
        resolved_skills=resolved_skills,
        questions_by_skill=questions_by_skill,
        experience_level=experience_level,
        target_count=payload.question_count,
        seen_question_ids=seen_question_ids,
    )
    if not chosen:
        raise NoQuestionsAvailableError(
            "No curated questions are available for the selected track yet."
        )
    return QuestionSelection(
        experience_level=experience_level,
        targeted_skills=resolved_skills,
        questions=chosen,
        seen_question_ids=seen_question_ids,
    )


def preview_assessment_for_user(
    db: Session,
    user_id: int,
    payload: AssessmentSelectionRequest,
) -> dict:
    """Describe the assessment the student would get now, without creating it."""
    validate_field_and_path(
        db,
        payload.career_field_id,
        payload.technology_path_id,
    )
    selection = _choose_questions(db, user_id, payload)
    covered_skill_ids = {question.skill_id for question, _ in selection.questions}
    return {
        "total_questions": len(selection.questions),
        "repeated_questions_count": sum(
            question.id in selection.seen_question_ids
            for question, _ in selection.questions
        ),
        "targeted_skills_count": len(selection.targeted_skills),
        "skills_not_covered": [
            skill["name"]
            for skill in selection.targeted_skills
            if skill["id"] not in covered_skill_ids
        ],
    }


def close_in_progress(
    db: Session,
    attempts: Query,
    force_new: bool,
    message: str,
) -> None:
    """Abandon unfinished attempts if asked to, and otherwise refuse to start."""
    in_progress = (
        attempts.filter(Assessment.status == "in_progress").with_for_update().all()
    )
    if in_progress and not force_new:
        raise AssessmentInProgressError(message)
    for assessment in in_progress:
        assessment.status = "abandoned"
    db.flush()


def _shuffle_options(
    question: Question,
    assessment_id: int,
) -> tuple[list[dict[str, str]] | None, str]:
    """Return the options in a new order, with the matching correct letter.

    The question bank favours some letters, which would reward guessing. The
    order is fixed per assessment, and only the snapshot is affected.
    """
    if question.question_type != "mcq" or not question.options:
        return question.options, question.correct_answer
    shuffled = list(question.options)
    random.Random(f"{assessment_id}:{question.id}").shuffle(shuffled)
    correct_answer = question.correct_answer
    options = []
    for position, option in zip(question.options, shuffled, strict=True):
        options.append({"key": position["key"], "text": option["text"]})
        if option["key"] == question.correct_answer:
            correct_answer = position["key"]
    return options, correct_answer


def save_new_assessment(
    db: Session,
    assessment: Assessment,
    questions: list[tuple[Question, str]],
    in_progress_message: str,
) -> Assessment:
    """Save an assessment with a snapshot of each `(question, skill_scope)`."""
    assessment.status = "in_progress"
    assessment.total_questions = len(questions)
    assessment.correct_count = 0
    db.add(assessment)
    try:
        db.flush()
        for idx, (question, skill_scope) in enumerate(questions, start=1):
            options, correct_answer = _shuffle_options(question, assessment.id)
            db.add(
                AssessmentQuestion(
                    assessment_id=assessment.id,
                    question_id=question.id,
                    skill_id=question.skill_id,
                    topic_id=question.topic_id,
                    skill_scope=skill_scope,
                    order_index=idx,
                    question_type=question.question_type,
                    difficulty=question.difficulty,
                    prompt_snapshot=question.prompt,
                    options_snapshot=options,
                    correct_answer_snapshot=correct_answer,
                    accepted_answers_snapshot=question.accepted_answers,
                    explanation_snapshot=question.explanation,
                )
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AssessmentInProgressError(in_progress_message) from exc
    return get_user_assessment_detail(db, assessment.user_id, assessment.id)


def create_assessment_for_user(
    db: Session,
    user_id: int,
    payload: AssessmentCreateRequest,
) -> Assessment:
    """Create a new assessment session for the authenticated student."""
    validate_field_and_path(
        db,
        payload.career_field_id,
        payload.technology_path_id,
    )

    # Serialize concurrent creation, so attempt numbers and replacing an
    # unfinished attempt are free of races.
    lock_student(db, user_id)

    message = "An assessment for this track is already in progress."
    attempts = db.query(Assessment).filter(
        Assessment.user_id == user_id,
        Assessment.career_field_id == payload.career_field_id,
        Assessment.technology_path_id == payload.technology_path_id,
    )
    close_in_progress(db, attempts, payload.force_new, message)

    selection = _choose_questions(db, user_id, payload)
    return save_new_assessment(
        db,
        Assessment(
            user_id=user_id,
            career_field_id=payload.career_field_id,
            technology_path_id=payload.technology_path_id,
            experience_level=selection.experience_level,
            attempt_number=attempts.count() + 1,
        ),
        selection.questions,
        message,
    )


def list_user_assessments(db: Session, user_id: int) -> list[Assessment]:
    """List assessments owned by `user_id`, most recent first."""
    return (
        db.query(Assessment)
        .options(
            selectinload(Assessment.career_field),
            selectinload(Assessment.technology_path),
        )
        .filter(Assessment.user_id == user_id)
        .order_by(Assessment.started_at.desc(), Assessment.id.desc())
        .all()
    )


def get_user_assessment_detail(
    db: Session,
    user_id: int,
    assessment_id: int,
) -> Assessment:
    """Fetch a single assessment and its ordered questions if owned by `user_id`."""
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.career_field),
            selectinload(Assessment.technology_path),
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.skill),
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.topic),
        )
        .filter(
            Assessment.id == assessment_id,
            Assessment.user_id == user_id,
        )
        .first()
    )
    if assessment is None:
        raise AssessmentNotFoundError("Assessment not found.")
    return assessment


def _lock_in_progress_assessment(
    db: Session,
    user_id: int,
    assessment_id: int,
) -> None:
    """Lock the assessment row, so saving and submitting take turns."""
    assessment = (
        db.query(Assessment)
        .filter(
            Assessment.id == assessment_id,
            Assessment.user_id == user_id,
        )
        .populate_existing()
        .with_for_update()
        .first()
    )
    if assessment is None:
        raise AssessmentNotFoundError("Assessment not found.")
    if assessment.status != "in_progress":
        raise AssessmentAlreadySubmittedError(
            "This assessment has already been submitted or closed."
        )


def _map_answers_to_questions(
    assessment: Assessment,
    payload: AssessmentAnswersRequest,
) -> dict[int, str | None]:
    """Return the answers by question id, refusing other assessments' questions."""
    question_ids = {q.id for q in assessment.questions}
    answers: dict[int, str | None] = {}
    for item in payload.answers:
        if item.assessment_question_id not in question_ids:
            raise InvalidAnswerPayloadError(
                f"Question {item.assessment_question_id} does not belong to this assessment."
            )
        answers[item.assessment_question_id] = item.submitted_answer
    return answers


def save_draft_answers(
    db: Session,
    user_id: int,
    assessment_id: int,
    payload: DraftAnswersRequest,
) -> None:
    """Keep answers for later, without grading them."""
    _lock_in_progress_assessment(db, user_id, assessment_id)
    assessment = get_user_assessment_detail(db, user_id, assessment_id)
    answers = _map_answers_to_questions(assessment, payload)
    for question in assessment.questions:
        if question.id in answers:
            question.draft_answer = answers[question.id] or None
    db.commit()


def submit_assessment_answers(
    db: Session,
    user_id: int,
    assessment_id: int,
    payload: AssessmentSubmitRequest,
) -> Assessment:
    """Evaluate submitted answers deterministically and persist skill results."""
    # Lock the student first: whether a question is a repeat depends on their
    # other submissions, and assessment creation takes locks in this order too.
    lock_student(db, user_id)

    _lock_in_progress_assessment(db, user_id, assessment_id)
    assessment = get_user_assessment_detail(db, user_id, assessment_id)
    submitted_map = _map_answers_to_questions(assessment, payload)

    now = datetime.now(timezone.utc)
    total_correct = 0
    skill_stats: dict[int, dict] = {}

    for aq in assessment.questions:
        raw_answer = submitted_map.get(aq.id)
        cleaned_answer = (
            raw_answer.strip()
            if isinstance(raw_answer, str) and raw_answer.strip()
            else None
        )
        is_correct = _is_answer_correct(
            question_type=aq.question_type,
            submitted_answer=cleaned_answer,
            correct_answer=aq.correct_answer_snapshot,
            accepted_answers=aq.accepted_answers_snapshot,
        )
        if is_correct:
            total_correct += 1

        db.add(
            StudentAnswer(
                assessment_id=assessment.id,
                assessment_question_id=aq.id,
                submitted_answer=cleaned_answer,
                is_correct=is_correct,
                answered_at=now,
            )
        )
        aq.draft_answer = None

        if aq.skill_id not in skill_stats:
            skill_stats[aq.skill_id] = {
                "skill_scope": aq.skill_scope,
                "total": 0,
                "correct": 0,
            }
        skill_stats[aq.skill_id]["total"] += 1
        if is_correct:
            skill_stats[aq.skill_id]["correct"] += 1

    total_questions = len(assessment.questions)
    overall_score = (
        round((total_correct / total_questions) * 100.0, 2)
        if total_questions > 0
        else 0.0
    )

    assessment.correct_count = total_correct
    assessment.total_questions = total_questions
    assessment.score_percentage = overall_score
    assessment.status = "submitted"
    assessment.submitted_at = now

    try:
        db.flush()
        evidence_by_skill = _summarize_evidence_by_skill(
            grade_assessment_evidence(db, assessment)
        )
        for skill_id, stats in skill_stats.items():
            evidence = evidence_by_skill[skill_id]
            db.add(
                SkillAssessmentResult(
                    assessment_id=assessment.id,
                    skill_id=skill_id,
                    skill_scope=stats["skill_scope"],
                    total_questions=stats["total"],
                    correct_count=stats["correct"],
                    score_percentage=round(
                        (stats["correct"] / stats["total"]) * 100.0, 2
                    ),
                    proficiency_band=evidence.band,
                    is_gap=evidence.is_gap,
                )
            )
        db.flush()
        record_assessment_intelligence(db, assessment)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AssessmentAlreadySubmittedError(
            "This assessment has already been submitted or closed."
        ) from exc
    except Exception:
        db.rollback()
        raise

    return assessment


def get_assessment_results_data(
    db: Session,
    user_id: int,
    assessment_id: int,
) -> dict:
    """Build the full assessment score, skill breakdown, gap report, and review."""
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.career_field),
            selectinload(Assessment.technology_path),
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.skill),
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.topic),
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.student_answer),
            selectinload(Assessment.skill_results).selectinload(SkillAssessmentResult.skill),
        )
        .filter(
            Assessment.id == assessment_id,
            Assessment.user_id == user_id,
        )
        .first()
    )
    if assessment is None:
        raise AssessmentNotFoundError("Assessment not found.")
    if assessment.status != "submitted":
        raise AssessmentAlreadySubmittedError(
            "Results are only available after the assessment has been submitted."
        )

    sorted_skill_results = sorted(
        assessment.skill_results,
        key=lambda r: (r.score_percentage, r.skill.name),
    )

    # Bands come from the original answers, not the stored results, so attempts
    # made before the evidence rules existed are shown consistently.
    graded = grade_assessment_evidence(db, assessment)
    evidence_by_skill = _summarize_evidence_by_skill(graded)

    repeated_question_ids = {g.question_id for g in graded if g.is_repeat}

    untested_skills: list[str] = []
    if assessment.technology_path_id is not None:
        _, _, common_skills, path_specific_skills = get_resolved_skills_for_path(
            db,
            assessment.technology_path_id,
        )
        assessed_skill_ids = {r.skill_id for r in sorted_skill_results}
        untested_skills = [
            s["name"]
            for s in _interleave_skills(common_skills, path_specific_skills)
            if s["id"] not in assessed_skill_ids
        ]

    strong_skills: list[str] = []
    moderate_skills: list[str] = []
    developing_skills: list[str] = []
    gap_skills: list[str] = []
    insufficient_evidence_skills: list[str] = []
    common_totals = [0, 0]
    path_totals = [0, 0]

    for res in sorted_skill_results:
        {
            "strong": strong_skills,
            "moderate": moderate_skills,
            "developing": developing_skills,
            "needs_improvement": gap_skills,
            INSUFFICIENT_EVIDENCE: insufficient_evidence_skills,
        }[evidence_by_skill[res.skill_id].band].append(res.skill.name)

        if res.skill_scope == "common":
            common_totals[0] += res.correct_count
            common_totals[1] += res.total_questions
        elif res.skill_scope == "path_specific":
            path_totals[0] += res.correct_count
            path_totals[1] += res.total_questions

    common_score = (
        round((common_totals[0] / common_totals[1]) * 100.0, 2)
        if common_totals[1] > 0
        else None
    )
    path_score = (
        round((path_totals[0] / path_totals[1]) * 100.0, 2)
        if path_totals[1] > 0
        else None
    )

    recommendations: list[str] = []
    if gap_skills:
        recommendations.append(
            f"Build foundational mastery first in: {', '.join(gap_skills[:4])}."
        )
    if developing_skills:
        recommendations.append(
            f"Close developing skill gaps with targeted practice in: {', '.join(developing_skills[:4])}."
        )
    if moderate_skills:
        recommendations.append(
            f"Solidify intermediate concepts and edge cases in: {', '.join(moderate_skills[:3])}."
        )
    if insufficient_evidence_skills:
        recommendations.append(
            "Answer more new questions to verify: "
            f"{', '.join(insufficient_evidence_skills)}."
        )
    if untested_skills:
        recommendations.append(
            f"Skills not yet covered in this baseline: {', '.join(untested_skills)}."
        )
    if strong_skills and not (
        gap_skills
        or developing_skills
        or moderate_skills
        or insufficient_evidence_skills
    ):
        recommendations.append(
            "Strong baseline performance across all assessed skills. Move forward with higher-difficulty practice."
        )

    reviews = [
        {
            "assessment_question_id": aq.id,
            "order_index": aq.order_index,
            "skill_name": aq.skill.name,
            "topic_name": aq.topic.name,
            "difficulty": aq.difficulty,
            "question_type": aq.question_type,
            "prompt": aq.prompt_snapshot,
            "options": aq.options_snapshot,
            "submitted_answer": (
                aq.student_answer.submitted_answer if aq.student_answer else None
            ),
            "correct_answer": aq.correct_answer_snapshot,
            "is_correct": (
                aq.student_answer.is_correct if aq.student_answer else False
            ),
            "is_repeat": aq.question_id in repeated_question_ids,
            "explanation": aq.explanation_snapshot,
        }
        for aq in sorted(assessment.questions, key=lambda q: q.order_index)
    ]

    return {
        "assessment": serialize_assessment_summary(assessment),
        "skill_results": [
            {
                "skill_id": r.skill_id,
                "skill_name": r.skill.name,
                "skill_scope": r.skill_scope,
                "total_questions": r.total_questions,
                "correct_count": r.correct_count,
                "score_percentage": evidence_by_skill[r.skill_id].score_percentage,
                "evidence_questions_count": (
                    evidence_by_skill[r.skill_id].question_count
                ),
                "evidence_correct_count": evidence_by_skill[r.skill_id].correct_count,
                "proficiency_band": evidence_by_skill[r.skill_id].band,
                "is_provisional": evidence_by_skill[r.skill_id].provisional,
                "is_gap": evidence_by_skill[r.skill_id].is_gap,
            }
            for r in sorted_skill_results
        ],
        "skill_gap_report": {
            "overall_proficiency_band": _summarize_evidence(graded).band,
            "common_skills_score": common_score,
            "path_specific_skills_score": path_score,
            "strong_skills": strong_skills,
            "moderate_skills": moderate_skills,
            "developing_skills": developing_skills,
            "gap_skills": gap_skills,
            "insufficient_evidence_skills": insufficient_evidence_skills,
            "untested_skills": untested_skills,
            "recommended_next_steps": recommendations,
        },
        "question_reviews": reviews,
    }


def serialize_assessment_summary(assessment: Assessment) -> dict:
    return {
        "id": assessment.id,
        "career_field_id": assessment.career_field_id,
        "career_field_name": (
            assessment.career_field.name if assessment.career_field else None
        ),
        "technology_path_id": assessment.technology_path_id,
        "technology_path_name": (
            assessment.technology_path.name if assessment.technology_path else None
        ),
        "experience_level": assessment.experience_level,
        "opportunity_id": assessment.opportunity_id,
        "focus_label": assessment.focus_label,
        "attempt_number": assessment.attempt_number,
        "status": assessment.status,
        "total_questions": assessment.total_questions,
        "correct_count": assessment.correct_count,
        "score_percentage": assessment.score_percentage,
        "started_at": assessment.started_at,
        "submitted_at": assessment.submitted_at,
    }


def serialize_assessment_detail(db: Session, assessment: Assessment) -> dict:
    """Serialize an assessment for answering, marking questions seen before it.

    Repeats are worked out when read: an unfinished assessment's question can
    become a repeat if the student meets its answer elsewhere in the meantime.
    """
    summary = serialize_assessment_summary(assessment)
    seen_question_ids = revealed_question_ids(
        db,
        user_id=assessment.user_id,
        question_ids=[aq.question_id for aq in assessment.questions],
        before_assessment=assessment if assessment.status == "submitted" else None,
    )
    questions = [
        {
            "id": aq.id,
            "order_index": aq.order_index,
            "skill_id": aq.skill_id,
            "skill_name": aq.skill.name,
            "skill_scope": aq.skill_scope,
            "topic_id": aq.topic_id,
            "topic_name": aq.topic.name,
            "question_type": aq.question_type,
            "difficulty": aq.difficulty,
            "prompt": aq.prompt_snapshot,
            "options": aq.options_snapshot,
            "is_repeat": aq.question_id in seen_question_ids,
            "draft_answer": aq.draft_answer,
        }
        for aq in sorted(assessment.questions, key=lambda q: q.order_index)
    ]
    return {
        **summary,
        "repeated_questions_count": sum(q["is_repeat"] for q in questions),
        "questions": questions,
    }
