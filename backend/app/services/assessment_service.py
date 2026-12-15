from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import zip_longest
import logging

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    SkillAssessmentResult,
    StudentAnswer,
)
from app.models.catalog import Question
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.schemas.assessment import (
    AssessmentCreateRequest,
    AssessmentSubmitRequest,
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


def _select_questions_deterministically(
    resolved_skills: list[dict],
    questions_by_skill: dict[int, list[Question]],
    experience_level: str,
    target_count: int,
) -> list[tuple[Question, str]]:
    """Select balanced questions across interleaved common and path-specific skills.

    Covers every eligible skill once before repeating any skill, spreads
    difficulty targets across the whole assessment, and logs explicit fallbacks
    if a skill lacks a question at the scheduled difficulty.
    """
    skill_scope_map = {s["id"]: s["skill_scope"] for s in resolved_skills}
    ordered_skills = [s for s in resolved_skills if questions_by_skill.get(s["id"])]

    if not ordered_skills:
        return []

    total_available = sum(len(questions_by_skill[s["id"]]) for s in ordered_skills)
    final_target = min(target_count, total_available)

    preferred_order = DIFFICULTY_ORDER_BY_LEVEL[experience_level]
    difficulty_remaining = _compute_difficulty_quotas(experience_level, final_target)
    difficulty_schedule = _build_spread_difficulty_schedule(
        difficulty_remaining,
        preferred_order,
        final_target,
    )

    pool: dict[int, dict[str, list[Question]]] = {}
    for skill in ordered_skills:
        buckets: dict[str, list[Question]] = {
            "beginner": [],
            "intermediate": [],
            "advanced": [],
        }
        for q in sorted(questions_by_skill[skill["id"]], key=lambda item: item.id):
            if q.difficulty in buckets:
                buckets[q.difficulty].append(q)
        pool[skill["id"]] = buckets

    selected: list[tuple[Question, str]] = []
    selected_ids: set[int] = set()

    def pick_from_skill(skill_id: int, target_diff: str) -> Question | None:
        buckets = pool[skill_id]
        if buckets[target_diff]:
            chosen = buckets[target_diff].pop(0)
            if difficulty_remaining[target_diff] > 0:
                difficulty_remaining[target_diff] -= 1
            return chosen

        # Explicit fallback order when target_diff is unavailable for this skill:
        # prefer remaining difficulties with open quota first, then experience order.
        quota_candidates = [
            diff
            for diff in preferred_order
            if difficulty_remaining.get(diff, 0) > 0 and buckets[diff]
        ]
        fallback_order = quota_candidates + [
            diff for diff in preferred_order if diff not in quota_candidates and buckets[diff]
        ]
        if fallback_order:
            fallback_diff = fallback_order[0]
            chosen = buckets[fallback_diff].pop(0)
            if difficulty_remaining.get(fallback_diff, 0) > 0:
                difficulty_remaining[fallback_diff] -= 1
            logger.debug(
                "Difficulty fallback for skill_id=%s: requested=%s selected=%s",
                skill_id,
                target_diff,
                fallback_diff,
            )
            return chosen
        return None

    skill_index = 0
    num_skills = len(ordered_skills)
    while len(selected) < final_target:
        progress = False
        attempts = 0
        while attempts < num_skills and len(selected) < final_target:
            skill = ordered_skills[skill_index % num_skills]
            skill_index += 1
            attempts += 1

            target_diff = difficulty_schedule[len(selected)]
            question = pick_from_skill(skill["id"], target_diff)
            if question is not None and question.id not in selected_ids:
                selected_ids.add(question.id)
                selected.append((question, skill_scope_map[skill["id"]]))
                progress = True
        if not progress:
            break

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

    # Lock the user row on PostgreSQL to serialize concurrent assessment creation
    # and keep attempt numbering / force_new transitions race-free.
    db.query(User.id).filter(User.id == user_id).with_for_update().first()

    in_progress = (
        db.query(Assessment)
        .filter(
            Assessment.user_id == user_id,
            Assessment.career_field_id == payload.career_field_id,
            Assessment.technology_path_id == payload.technology_path_id,
            Assessment.status == "in_progress",
        )
        .with_for_update()
        .all()
    )
    if in_progress:
        if not payload.force_new:
            raise AssessmentInProgressError(
                "An assessment for this track is already in progress."
            )
        for old_assessment in in_progress:
            old_assessment.status = "abandoned"
        db.flush()

    profile = (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == user_id)
        .first()
    )
    experience_level = _normalize_experience_level(
        payload.experience_level,
        profile,
    )

    _, _, common_skills, path_specific_skills = get_resolved_skills_for_path(
        db,
        payload.technology_path_id,
    )
    resolved_skills = _interleave_skills(common_skills, path_specific_skills)
    skill_ids = [skill["id"] for skill in resolved_skills]

    if not skill_ids:
        raise NoQuestionsAvailableError(
            "No skills are mapped to the selected career track."
        )

    active_questions = (
        db.query(Question)
        .filter(
            Question.skill_id.in_(skill_ids),
            Question.is_active.is_(True),
        )
        .order_by(Question.id)
        .all()
    )

    questions_by_skill: dict[int, list[Question]] = defaultdict(list)
    for question in active_questions:
        questions_by_skill[question.skill_id].append(question)

    chosen_questions = _select_questions_deterministically(
        resolved_skills=resolved_skills,
        questions_by_skill=questions_by_skill,
        experience_level=experience_level,
        target_count=payload.question_count,
    )
    if not chosen_questions:
        raise NoQuestionsAvailableError(
            "No curated questions are available for the selected track yet."
        )

    previous_attempts = (
        db.query(func.count(Assessment.id))
        .filter(
            Assessment.user_id == user_id,
            Assessment.career_field_id == payload.career_field_id,
            Assessment.technology_path_id == payload.technology_path_id,
        )
        .scalar()
    ) or 0

    assessment = Assessment(
        user_id=user_id,
        career_field_id=payload.career_field_id,
        technology_path_id=payload.technology_path_id,
        experience_level=experience_level,
        attempt_number=previous_attempts + 1,
        status="in_progress",
        total_questions=len(chosen_questions),
        correct_count=0,
        score_percentage=None,
    )
    db.add(assessment)

    try:
        db.flush()
        for idx, (question, skill_scope) in enumerate(chosen_questions, start=1):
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
                    options_snapshot=question.options,
                    correct_answer_snapshot=question.correct_answer,
                    accepted_answers_snapshot=question.accepted_answers,
                    explanation_snapshot=question.explanation,
                )
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AssessmentInProgressError(
            "An assessment for this track is already in progress."
        ) from exc

    return get_user_assessment_detail(db, user_id, assessment.id)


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

    # Acquire a row-level lock on the Assessment row in PostgreSQL before grading
    # so concurrent submissions serialize cleanly instead of racing.
    locked_assessment = (
        db.query(Assessment)
        .filter(
            Assessment.id == assessment_id,
            Assessment.user_id == user_id,
        )
        .with_for_update()
        .first()
    )
    if locked_assessment is None:
        raise AssessmentNotFoundError("Assessment not found.")
    if locked_assessment.status != "in_progress":
        raise AssessmentAlreadySubmittedError(
            "This assessment has already been submitted or closed."
        )

    assessment = get_user_assessment_detail(db, user_id, assessment_id)

    questions_by_id = {q.id: q for q in assessment.questions}
    submitted_map: dict[int, str | None] = {}
    for item in payload.answers:
        if item.assessment_question_id not in questions_by_id:
            raise InvalidAnswerPayloadError(
                f"Question {item.assessment_question_id} does not belong to this assessment."
            )
        submitted_map[item.assessment_question_id] = item.submitted_answer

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
        else:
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
        "career_field_name": assessment.career_field.name,
        "technology_path_id": assessment.technology_path_id,
        "technology_path_name": assessment.technology_path.name,
        "experience_level": assessment.experience_level,
        "attempt_number": assessment.attempt_number,
        "status": assessment.status,
        "total_questions": assessment.total_questions,
        "correct_count": assessment.correct_count,
        "score_percentage": assessment.score_percentage,
        "started_at": assessment.started_at,
        "submitted_at": assessment.submitted_at,
    }


def serialize_assessment_detail(assessment: Assessment) -> dict:
    summary = serialize_assessment_summary(assessment)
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
        }
        for aq in sorted(assessment.questions, key=lambda q: q.order_index)
    ]
    return {**summary, "questions": questions}
