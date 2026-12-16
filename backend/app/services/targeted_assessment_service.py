"""Assessments aimed at the skills one job asks for.

They use the same questions, grading and evidence ledger as track assessments,
so a result updates the global skill profile and every job that needs the skill.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.assessment import Assessment
from app.models.catalog import Question
from app.models.opportunity import Opportunity
from app.services.assessment_service import (
    DIFFICULTY_ORDER_BY_LEVEL,
    NoQuestionsAvailableError,
    close_in_progress,
    resolve_experience_level,
    save_new_assessment,
    select_questions,
)
from app.services.intelligence_service import (
    get_skill_snapshots,
    lock_student,
    revealed_question_ids,
)
from app.services.opportunity_service import get_opportunity_for_user
from app.services.readiness import GAP, MET, UNVERIFIED, skill_status
from app.services.scoring import DEFAULT_POLICY

# Fewer questions than this can never give a skill a proficiency band.
QUESTIONS_PER_SKILL = DEFAULT_POLICY.min_questions_for_band
MAX_SKILLS = 8

SCOPE = "opportunity"

INCLUDED = "included"
ALREADY_MET = "already_met"
NO_NEW_QUESTIONS = "no_new_questions"
OVER_LIMIT = "over_limit"


class InvalidTargetError(Exception):
    """Raised when a requested skill is not one the opportunity asks for."""


@dataclass(frozen=True)
class SkillPlan:
    """Whether and how a job's skill will be covered by the assessment."""

    skill_id: int
    skill_name: str
    importance: str
    status: str
    decision: str
    planned_questions: int
    # False when even answering every planned question leaves too little evidence.
    can_reach_level: bool


@dataclass(frozen=True)
class TargetedPlan:
    opportunity: Opportunity
    skills: list[SkillPlan]
    new_questions: dict[int, list[Question]]


def _importance_by_skill(opportunity: Opportunity) -> dict[int, str]:
    """Map each linked skill to its highest importance, in requirement order."""
    importance: dict[int, str] = {}
    for requirement in opportunity.requirements:
        for link in requirement.skill_links:
            if importance.get(link.skill_id) != "required":
                importance[link.skill_id] = requirement.importance
    return importance


def _new_questions_by_skill(
    db: Session,
    user_id: int,
    skill_ids: Sequence[int],
) -> dict[int, list[Question]]:
    """Return active questions whose answers the student has not been shown."""
    questions = (
        db.query(Question)
        .filter(
            Question.skill_id.in_(skill_ids),
            Question.is_active.is_(True),
            Question.difficulty.in_(DIFFICULTY_ORDER_BY_LEVEL["beginner"]),
        )
        .order_by(Question.id)
        .all()
    )
    seen = revealed_question_ids(
        db, user_id=user_id, question_ids=[question.id for question in questions]
    )
    by_skill: dict[int, list[Question]] = defaultdict(list)
    for question in questions:
        if question.id not in seen:
            by_skill[question.skill_id].append(question)
    return by_skill


def plan_targeted_assessment(
    db: Session,
    user_id: int,
    opportunity_id: int,
    skill_ids: Sequence[int] | None = None,
    *,
    for_update: bool = False,
) -> TargetedPlan:
    """Decide which of the job's skills to assess, without saving anything.

    Unverified skills come first, then gaps; required before preferred. Skills
    already met are left out unless asked for or nothing else is left. Repeats
    are never used: they could not change any result.
    """
    opportunity = get_opportunity_for_user(
        db, user_id, opportunity_id, for_update=for_update
    )
    importance = _importance_by_skill(opportunity)
    if skill_ids is not None:
        if not set(skill_ids) <= importance.keys():
            raise InvalidTargetError(
                "Choose only skills linked to this opportunity's requirements."
            )
        importance = {i: importance[i] for i in importance if i in set(skill_ids)}

    snapshots = get_skill_snapshots(db, user_id, importance.keys())
    status = {
        i: skill_status(snapshots[i]["proficiency_band"]) for i in importance
    }
    new_questions = _new_questions_by_skill(db, user_id, list(importance))

    ordered = sorted(
        importance,
        key=lambda i: (
            (UNVERIFIED, GAP, MET).index(status[i]),
            importance[i] != "required",
        ),
    )
    skip_met = skill_ids is None and any(s != MET for s in status.values())

    plans: list[SkillPlan] = []
    included = 0
    for skill_id in ordered:
        planned = min(QUESTIONS_PER_SKILL, len(new_questions[skill_id]))
        if skip_met and status[skill_id] == MET:
            decision = ALREADY_MET
        elif not planned:
            decision = NO_NEW_QUESTIONS
        elif included == MAX_SKILLS:
            decision = OVER_LIMIT
        else:
            decision = INCLUDED
            included += 1
        answered = snapshots[skill_id]["graded_questions_count"]
        plans.append(
            SkillPlan(
                skill_id=skill_id,
                skill_name=snapshots[skill_id]["skill_name"],
                importance=importance[skill_id],
                status=status[skill_id],
                decision=decision,
                planned_questions=planned if decision == INCLUDED else 0,
                can_reach_level=answered + planned >= QUESTIONS_PER_SKILL,
            )
        )
    return TargetedPlan(opportunity, plans, new_questions)


def create_targeted_assessment(
    db: Session,
    user_id: int,
    opportunity_id: int,
    *,
    skill_ids: Sequence[int] | None = None,
    experience_level: str | None = None,
    force_new: bool = False,
) -> Assessment:
    """Start an assessment covering the job's unverified and weak skills."""
    # The student is always locked first, as in every other evidence write.
    lock_student(db, user_id)
    plan = plan_targeted_assessment(
        db, user_id, opportunity_id, skill_ids, for_update=True
    )
    attempts = db.query(Assessment).filter(
        Assessment.user_id == user_id,
        Assessment.opportunity_id == opportunity_id,
    )
    close_in_progress(
        db, attempts, force_new, "An assessment for this job is already in progress."
    )

    chosen = [item for item in plan.skills if item.decision == INCLUDED]
    if not chosen:
        raise NoQuestionsAvailableError(
            "There are no new questions for this job's skills. Link requirements "
            "to skills, or check back when more questions have been added."
        )
    level = resolve_experience_level(db, user_id, experience_level)
    questions = select_questions(
        resolved_skills=[
            {"id": item.skill_id, "skill_scope": SCOPE} for item in chosen
        ],
        questions_by_skill=plan.new_questions,
        experience_level=level,
        target_count=sum(item.planned_questions for item in chosen),
        seen_question_ids=set(),
    )
    opportunity = plan.opportunity
    return save_new_assessment(
        db,
        Assessment(
            user_id=user_id,
            opportunity_id=opportunity.id,
            # Kept on the assessment, so it still has a name if the job is deleted.
            focus_label=f"{opportunity.title} at {opportunity.company_name}",
            experience_level=level,
            attempt_number=attempts.count() + 1,
        ),
        questions,
        "An assessment for this job is already in progress.",
    )
