"""Reads the facts the agents need, through the services that already own them."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session, joinedload

from app.models.agent_run import AgentRun, AgentStep
from app.models.catalog import Question, Skill as CatalogSkill, Topic
from app.models.opportunity import Opportunity
from app.services.agents.contracts import (
    Finding,
    OpportunityFacts,
    PlanFacts,
    Skill,
    Source,
    StudyStep,
    TutorNote,
)
from app.services.agents.words import shared_words
from app.services.intelligence_service import (
    get_topics_needing_revision,
    revealed_question_ids,
)
from app.services.journey_service import get_preparation_plan
from app.services.opportunity_service import get_opportunity_for_user
from app.services.readiness import GAP, MET, UNVERIFIED, job_state
from app.services.requirement_service import build_gap_report

MAX_EXPLANATIONS = 3
_WORK_ORDER = {GAP: 0, UNVERIFIED: 1, MET: 2}


class NoRequirementsError(Exception):
    """Raised when the student has not confirmed any requirement yet."""


@dataclass(frozen=True)
class JobContext:
    opportunity: OpportunityFacts
    plan: PlanFacts


def read_job_context(
    db: Session, user_id: int, opportunity_id: int, today: date
) -> JobContext:
    """Collect what Growwise's rules know about the job and the student."""
    job = get_opportunity_for_user(db, user_id, opportunity_id)
    report = build_gap_report(db, user_id, opportunity_id)
    if not report["items"]:
        raise NoRequirementsError("Add the job's requirements first.")
    plan = get_preparation_plan(db, user_id, opportunity_id, today)
    about = {
        skill.id: skill.description
        for skill in db.query(CatalogSkill).filter(
            CatalogSkill.id.in_(
                {s["skill_id"] for item in report["items"] for s in item["skills"]}
            )
        )
    }
    facts = PlanFacts(
        deadline=plan["deadline"],
        daily_minutes=plan["daily_minutes"],
        needed_minutes=plan["needed_minutes"],
        available_minutes=plan["available_minutes"],
        steps=[
            StudyStep(
                skill_id=step["skill_id"],
                skill_name=step["skill_name"],
                importance=step["importance"],
                minutes=step["minutes"],
                starts_on=step["starts_on"],
                ends_on=step["ends_on"],
                fits=step["fits"],
                topics=[topic["name"] for topic in step["topics"]]
                or [step["skill_name"]],
                about=about[step["skill_id"]],
            )
            for step in plan["steps"]
        ],
        skills_to_assess=plan["skills_to_assess"],
        can_assess=plan["can_assess"],
        uncovered_requirements=plan["uncovered_requirements"],
    )
    return JobContext(
        opportunity=OpportunityFacts(
            title=job.title,
            state=job_state(
                (i["status"] for i in report["items"] if i["counts_towards_readiness"]),
                has_requirements=True,
            ),
            coverage_percentage=report["coverage_percentage"],
            readiness_percentage=report["readiness_percentage"],
            findings=[
                Finding(
                    requirement_id=item["requirement_id"],
                    text=item["text"],
                    kind=item["kind"],
                    importance=item["importance"],
                    status=item["status"],
                    is_checkable=item["counts_towards_readiness"],
                    skill_match=item["skill_match"],
                    skills=[skill["skill_name"] for skill in item["skills"]],
                )
                for item in report["items"]
            ],
            skills=_skills(db, user_id, report, facts, about),
        ),
        plan=facts,
    )


def _skills(
    db: Session,
    user_id: int,
    report: dict,
    plan: PlanFacts,
    about: dict[int, str | None],
) -> list[Skill]:
    """List the job's skills in the order to work on them."""
    found: dict[int, dict] = {}
    for item in report["items"]:
        for skill in item["skills"]:
            entry = found.setdefault(skill["skill_id"], {**skill, "needed_for": []})
            entry["needed_for"].append(item["text"])
    weak = get_topics_needing_revision(db, user_id, list(found))
    topics: dict[int, list[Topic]] = {skill_id: [] for skill_id in found}
    for topic in (
        db.query(Topic)
        .filter(Topic.skill_id.in_(found))
        .order_by(Topic.display_order, Topic.id)
    ):
        topics[topic.skill_id].append(topic)

    planned = {step.skill_id: place for place, step in enumerate(plan.steps)}
    return [
        Skill(
            skill_id=skill_id,
            name=entry["skill_name"],
            about=about[skill_id],
            status=entry["status"],
            # Topics with recent mistakes first.
            topics=[
                topic.name
                for topic in sorted(topics[skill_id], key=lambda t: t.id not in weak)
            ]
            or [entry["skill_name"]],
            needed_for=entry["needed_for"],
        )
        for skill_id, entry in sorted(
            found.items(),
            key=lambda pair: (
                planned.get(pair[0], len(planned)),
                _WORK_ORDER[pair[1]["status"]],
                pair[1]["skill_name"],
            ),
        )
    ]


def describe_skill(skill: Skill) -> Source:
    covers = f"Topics: {', '.join(skill.topics)}."
    return Source(
        title=f"About {skill.name}",
        text=f"{skill.about} {covers}" if skill.about else covers,
    )


def read_sources(
    db: Session, user_id: int, skill: Skill, question: str | None = None
) -> list[Source]:
    """Return what Growwise itself has written about a skill.

    Explanations come only from questions whose answer the student has already
    seen. Others would give away future assessments. They are chosen by the words
    they share with the question: there is no semantic search.
    """
    sources = [describe_skill(skill)]
    questions = (
        db.query(Question.id, Question.explanation, Topic.name)
        .join(Topic, Topic.id == Question.topic_id)
        .filter(Question.skill_id == skill.skill_id, Question.explanation.is_not(None))
        .order_by(Question.id)
        .all()
    )
    seen = revealed_question_ids(
        db, user_id=user_id, question_ids=[row.id for row in questions]
    )
    wanted = question or skill.topics[0]
    explanations = sorted(
        (row for row in questions if row.id in seen),
        key=lambda row: -shared_words(wanted, f"{row.name} {row.explanation}"),
    )
    return sources + [
        Source(title=f"From a question you answered: {row.name}", text=row.explanation)
        for row in explanations[:MAX_EXPLANATIONS]
    ]


def read_practised_questions(db: Session, user_id: int) -> list[str]:
    """Return the interview questions the student got feedback on, for any job."""
    steps = (
        db.query(AgentStep)
        .join(AgentRun, AgentRun.id == AgentStep.run_id)
        .join(Opportunity, Opportunity.id == AgentRun.opportunity_id)
        .filter(Opportunity.user_id == user_id, AgentStep.agent == "interview")
        .all()
    )
    answered = {
        step.input_json["question_step_id"]
        for step in steps
        if step.action == "evaluate" and step.output_json
    }
    return [step.output_json["question"] for step in steps if step.id in answered]


def read_asked_questions(
    db: Session,
    user_id: int,
    skill_id: int | None = None,
) -> list[str]:
    """Return unique interview questions asked to `user_id` across sessions in order."""
    steps = (
        db.query(AgentStep)
        .join(AgentRun, AgentRun.id == AgentStep.run_id)
        .join(Opportunity, Opportunity.id == AgentRun.opportunity_id)
        .filter(
            Opportunity.user_id == user_id,
            AgentStep.agent == "interview",
            AgentStep.action == "ask",
            AgentStep.output_json.is_not(None),
        )
        .order_by(AgentStep.id.asc())
        .all()
    )
    ordered: list[str] = []
    seen: set[str] = set()
    for step in steps:
        output = step.output_json or {}
        if skill_id is not None and output.get("skill_id") != skill_id:
            continue
        question = output.get("question")
        if isinstance(question, str) and question and question not in seen:
            seen.add(question)
            ordered.append(question)
    return ordered


def read_tutor_notes(db: Session, user_id: int, skill: Skill) -> list[TutorNote]:
    """Return every question on a skill whose answer the student has already seen.

    The same rule as in `read_sources`: others would give away future assessments.
    """
    questions = (
        db.query(Question)
        .options(joinedload(Question.topic))
        .filter(Question.skill_id == skill.skill_id, Question.explanation.is_not(None))
        .order_by(Question.id)
        .all()
    )
    seen = revealed_question_ids(
        db, user_id=user_id, question_ids=[question.id for question in questions]
    )
    return [
        TutorNote(
            title=question.topic.name,
            question=question.prompt,
            answer=_write_out(question),
            text=question.explanation,
        )
        for question in questions
        if question.id in seen
    ]


def _write_out(question: Question) -> str:
    """The right answer in words. Questions with options only save its letter."""
    return next(
        (o["text"] for o in question.options or [] if o["key"] == question.correct_answer),
        question.correct_answer,
    )
