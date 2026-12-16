"""The student's preparation plan for a job, and the dashboard.

Both only combine what other services know. Nothing here is stored, so both
change by themselves with new evidence, requirements or deadlines.
"""

from datetime import date

from sqlalchemy.orm import Session, defer

from app.models.assessment import Assessment
from app.models.catalog import Topic
from app.models.intelligence import StudentSkillState
from app.models.opportunity import CLOSED_STATUSES, Opportunity
from app.services.intelligence_service import (
    get_skill_snapshots,
    get_topics_needing_revision,
)
from app.services.opportunity_service import get_opportunity_for_user
from app.services.planner import DEFAULT_DAILY_MINUTES, SkillGap, build_plan
from app.services.profile_service import get_profile_by_user_id
from app.services.readiness import (
    GAP,
    MET,
    UNMAPPED,
    UNVERIFIED,
    VERIFIED_READY,
    job_state,
    skill_status,
)
from app.services.requirement_service import build_gap_report
from app.services.targeted_assessment_service import plan_targeted_assessment

MAX_DASHBOARD_OPPORTUNITIES = 5
MAX_NEXT_STEPS = 3
MAX_NAMED_REQUIREMENTS = 3


def _skills_needing_action(report: dict) -> tuple[list[SkillGap], dict[int, str]]:
    """Return the proven gaps, and the skills to assess, behind unmet requirements.

    When any one of several skills is enough, only the strongest gap is planned:
    it is the shortest way to meet the requirement.
    """
    gaps: dict[int, SkillGap] = {}
    to_assess: dict[int, str] = {}
    for item in report["items"]:
        if not item["counts_towards_readiness"] or item["status"] in (MET, UNMAPPED):
            continue
        weak = [skill for skill in item["skills"] if skill["status"] == GAP]
        if item["skill_match"] == "any":
            # An unverified alternative may already be enough, so it goes first.
            weak = (
                [max(weak, key=lambda skill: skill["proficiency_score"])]
                if item["status"] == GAP
                else []
            )
        for skill in weak:
            known = gaps.get(skill["skill_id"])
            if known is None or known.importance != "required":
                gaps[skill["skill_id"]] = SkillGap(
                    skill_id=skill["skill_id"],
                    skill_name=skill["skill_name"],
                    importance=item["importance"],
                    band=skill["proficiency_band"],
                    score=skill["proficiency_score"],
                )
        for skill in item["skills"]:
            if skill["status"] == UNVERIFIED:
                to_assess[skill["skill_id"]] = skill["skill_name"]
    return list(gaps.values()), to_assess


def _new_questions_left(
    db: Session, user_id: int, opportunity_id: int, skill_ids: list[int]
) -> dict[int, int]:
    """Return how many new questions the student has left on each skill."""
    if not skill_ids:
        return {}
    plan = plan_targeted_assessment(db, user_id, opportunity_id, skill_ids)
    return {skill.skill_id: skill.new_questions_left for skill in plan.skills}


def _state(report: dict) -> str:
    return job_state(
        (i["status"] for i in report["items"] if i["counts_towards_readiness"]),
        has_requirements=bool(report["items"]),
    )


def _texts(items: list[dict]) -> str | None:
    """Name a few requirements, and count the rest."""
    if not items:
        return None
    shown = "; ".join(item["text"] for item in items[:MAX_NAMED_REQUIREMENTS])
    hidden = len(items) - MAX_NAMED_REQUIREMENTS
    return f"{shown}; and {hidden} more" if hidden > 0 else shown


def get_preparation_plan(
    db: Session, user_id: int, opportunity_id: int, today: date
) -> dict:
    """Plan the study of one job's proven gaps within the student's time."""
    opportunity = get_opportunity_for_user(db, user_id, opportunity_id)
    report = build_gap_report(db, user_id, opportunity_id)
    gaps, to_assess = _skills_needing_action(report)

    profile = get_profile_by_user_id(db, user_id)
    chosen_minutes = profile.daily_study_minutes if profile else None
    plan = build_plan(
        gaps,
        today=today,
        deadline=opportunity.application_deadline,
        daily_minutes=chosen_minutes or DEFAULT_DAILY_MINUTES,
    )

    skill_ids = [gap.skill_id for gap in gaps]
    new_questions = _new_questions_left(
        db, user_id, opportunity_id, [*skill_ids, *to_assess]
    )
    weak_topic_ids = get_topics_needing_revision(db, user_id, skill_ids)
    topics: dict[int, list[dict]] = {skill_id: [] for skill_id in skill_ids}
    for topic in (
        db.query(Topic)
        .filter(Topic.skill_id.in_(skill_ids))
        .order_by(Topic.display_order, Topic.id)
    ):
        topics[topic.skill_id].append(
            {"name": topic.name, "needs_revision": topic.id in weak_topic_ids}
        )

    return {
        "has_requirements": bool(report["items"]),
        "deadline": opportunity.application_deadline,
        "daily_minutes": chosen_minutes or DEFAULT_DAILY_MINUTES,
        "uses_default_minutes": chosen_minutes is None,
        "needed_minutes": plan.needed_minutes,
        "available_minutes": plan.available_minutes,
        "steps": [
            {
                "skill_id": step.gap.skill_id,
                "skill_name": step.gap.skill_name,
                "importance": step.gap.importance,
                "proficiency_band": step.gap.band,
                "proficiency_score": step.gap.score,
                "minutes": step.minutes,
                "starts_on": step.starts_on,
                "ends_on": step.ends_on,
                "fits": step.fits,
                "can_measure_again": new_questions[step.gap.skill_id] > 0,
                "topics": sorted(
                    topics[step.gap.skill_id],
                    key=lambda topic: not topic["needs_revision"],
                ),
            }
            for step in plan.steps
        ],
        "skills_to_assess": sorted(to_assess.values()),
        "can_assess": any(new_questions[skill_id] for skill_id in to_assess),
        "uncovered_requirements": [
            item["text"]
            for item in report["items"]
            if item["counts_towards_readiness"] and item["status"] == UNMAPPED
        ],
    }


def _is_past(opportunity: Opportunity, today: date) -> bool:
    deadline = opportunity.application_deadline
    return deadline is not None and deadline < today


def _job_step(db: Session, user_id: int, job: Opportunity, report: dict) -> dict | None:
    """Return the one most useful thing to do for this job, if any."""
    step = {"opportunity_id": job.id, "label": f"{job.title} at {job.company_name}"}
    if not report["items"]:
        return {"kind": "add_requirements", **step}
    gaps, to_assess = _skills_needing_action(report)
    new_questions = _new_questions_left(
        db, user_id, job.id, [*(gap.skill_id for gap in gaps), *to_assess]
    )
    assessable = sorted(to_assess[i] for i in to_assess if new_questions[i])
    if assessable:
        return {"kind": "assess_job", "detail": ", ".join(assessable), **step}
    if gaps:
        first = build_plan(
            gaps, today=date.min, deadline=None, daily_minutes=DEFAULT_DAILY_MINUTES
        ).steps[0]
        return {
            "kind": "study_skill",
            "detail": first.gap.skill_name,
            "can_measure_again": new_questions[first.gap.skill_id] > 0,
            **step,
        }
    if job.application_status not in ("interested", "preparing"):
        return None

    # Nothing is left to study or assess. That alone does not make them ready.
    unconfirmed = [
        item
        for item in report["items"]
        if not item["counts_towards_readiness"] or item["status"] != MET
    ]
    kind = "apply" if _state(report) == VERIFIED_READY else "check_yourself"
    return {"kind": kind, "detail": _texts(unconfirmed), **step}


def get_dashboard(db: Session, user_id: int, today: date) -> dict:
    """Answer: which jobs, which skills, how far along, and what next."""
    active = (
        db.query(Opportunity)
        .options(defer(Opportunity.job_description))
        .filter(
            Opportunity.user_id == user_id,
            Opportunity.application_status.not_in(CLOSED_STATUSES),
        )
        .all()
    )
    # Nearest deadline first, then no deadline, then passed ones.
    active.sort(
        key=lambda job: (
            _is_past(job, today),
            job.application_deadline is None,
            job.application_deadline or date.max,
            job.id,
        )
    )
    shown = active[:MAX_DASHBOARD_OPPORTUNITIES]
    reports = {job.id: build_gap_report(db, user_id, job.id) for job in shown}

    skill_ids = [
        skill_id
        for (skill_id,) in db.query(StudentSkillState.skill_id).filter_by(
            user_id=user_id
        )
    ]
    statuses = [
        skill_status(snapshot["proficiency_band"])
        for snapshot in get_skill_snapshots(db, user_id, skill_ids).values()
        if snapshot["evidence_count"]
    ]

    assessments = db.query(Assessment).filter_by(user_id=user_id)
    completed = assessments.filter_by(status="submitted").count()
    unfinished = (
        assessments.filter_by(status="in_progress")
        .order_by(Assessment.started_at.desc(), Assessment.id.desc())
        .first()
    )

    steps: list[dict] = []
    if get_profile_by_user_id(db, user_id) is None:
        steps.append({"kind": "complete_profile"})
    if unfinished:
        steps.append(
            {
                "kind": "resume_assessment",
                "assessment_id": unfinished.id,
                "label": unfinished.focus_label or unfinished.technology_path.name,
            }
        )
    if not active:
        steps.append({"kind": "add_opportunity"})
        if not completed and not unfinished:
            steps.append({"kind": "take_first_assessment"})
    for job in shown:
        if len(steps) >= MAX_NEXT_STEPS:
            break
        is_being_assessed = unfinished and unfinished.opportunity_id == job.id
        if _is_past(job, today) or is_being_assessed:
            continue
        step = _job_step(db, user_id, job, reports[job.id])
        if step:
            steps.append(step)

    def describe(job: Opportunity) -> dict:
        report = reports[job.id]
        counts = (report["required"], report["preferred"])
        return {
            "id": job.id,
            "title": job.title,
            "company_name": job.company_name,
            "application_deadline": job.application_deadline,
            "application_status": job.application_status,
            "coverage_percentage": report["coverage_percentage"],
            "readiness_percentage": report["readiness_percentage"],
            "met_count": sum(count[MET] for count in counts),
            "total_count": sum(sum(count.values()) for count in counts),
            "unverified_count": sum(count[UNVERIFIED] for count in counts),
            "unmapped_count": sum(count[UNMAPPED] for count in counts),
            "state": _state(report),
        }

    return {
        "active_opportunities_count": len(active),
        "opportunities": [describe(job) for job in shown],
        "skills": {
            "demonstrated": statuses.count(MET),
            "needs_work": statuses.count(GAP),
            "not_enough_evidence": statuses.count(UNVERIFIED),
        },
        "completed_assessments_count": completed,
        "next_steps": steps[:MAX_NEXT_STEPS],
    }
