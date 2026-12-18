"""Coordinates the four agents, and records how each one ended.

A run is a fixed sequence, so agents can never call each other in a loop:

    Opportunity Intelligence -> Planning -> Learning -> Interview

Each agent receives the checked output of the ones before it. Afterwards the
student can ask the Learning Agent questions, and practise with the Interview
Agent. Each of those is one more step, started only by the student.

Every run ends in `_end_run`: after its last step, at the next start of the server, or
when nothing happened for `STALE_AFTER`. An ended run or step never changes again.

The model works without a database connection held open. A model that fails never
hides the facts: the step is then "partial", and says why.
"""

import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.agent_run import AgentRun, AgentStep
from app.models.opportunity import Opportunity
from app.models.user import User
from app.services.agents import interview, learning, opportunity, planning
from app.services.agents.context import (
    NoRequirementsError,
    describe_skill,
    read_asked_questions,
    read_job_context,
    read_practised_questions,
    read_sources,
    read_tutor_notes,
)
from app.services.agents.contracts import (
    AnswerToCheck,
    InterviewQuestion,
    InterviewRequest,
    LearningRequest,
    LearningTurn,
    OpportunityFacts,
    OpportunityInsights,
    Plan,
    Skill,
)
from app.services.agents.model import ATTEMPTS, AgentError, AgentModel
from app.services.agents.retrieval import add_references, get_retriever
from app.services.llm_service import LLMService
from app.services.opportunity_service import get_opportunity_for_user

logger = logging.getLogger("growwise")

PIPELINE = (
    ("opportunity", "analyse"),
    ("planning", "plan"),
    ("learning", "explain"),
    ("interview", "ask"),
)
PIPELINE_SECONDS = 480.0
STEP_SECONDS = 180.0
# The most model calls that each could need, when every answer is tried again.
PIPELINE_CALLS = (
    ATTEMPTS * (1 + planning.MAX_DETAILED_STEPS)
    + learning.CALLS
    + interview.CALLS_TO_ASK
)
STEP_CALLS = max(learning.CALLS, interview.CALLS_TO_ASK, interview.CALLS_TO_EVALUATE)
# How much of the conversation the Learning Agent remembers.
MAX_EARLIER_TURNS = 2
MAX_EARLIER_TEXT = 600

UNFINISHED = ("pending", "running")
# Longer than any step may take. Work that shows no sign of life for this long has
# stopped without saying so, for example because the database was away.
STALE_AFTER = timedelta(minutes=15)


class AgentsBusyError(Exception):
    """Raised when the student's agents are still working."""


class AgentRunNotFoundError(Exception):
    """Raised when there is no run, skill or question to continue from."""


class AlreadyAnsweredError(Exception):
    """Raised when an interview question already has its feedback."""


# --- Reading -------------------------------------------------------------------


def _latest_run(db: Session, opportunity_id: int) -> AgentRun | None:
    return (
        db.query(AgentRun)
        .filter_by(opportunity_id=opportunity_id)
        .order_by(AgentRun.id.desc())
        .first()
    )


def _serialize_step(step: AgentStep) -> dict:
    output = step.output_json
    if step.agent == "interview" and step.action == "ask" and output:
        # They would give the answer away. The feedback shows them later.
        output = {key: value for key, value in output.items() if key != "key_points"}
    return {
        "id": step.id,
        "agent": step.agent,
        "action": step.action,
        "status": step.status,
        "error": step.error,
        "model": step.model,
        "input": step.input_json,
        "output": output,
        "started_at": step.started_at,
        "finished_at": step.finished_at,
    }


def _serialize(run: AgentRun) -> dict:
    return {
        "id": run.id,
        "status": run.status,
        "created_at": run.created_at,
        "finished_at": run.finished_at,
        "steps": [_serialize_step(step) for step in run.steps],
    }


def get_workspace(
    db: Session, user_id: int, opportunity_id: int, today: date
) -> dict:
    """Return the job's latest run, and whether the facts changed since."""
    get_opportunity_for_user(db, user_id, opportunity_id)
    run = _latest_run(db, opportunity_id)
    if run is None:
        return {"run": None, "is_outdated": False}
    if _end_if_stale(run):
        db.commit()
    facts = _saved_facts(run)
    is_outdated = False
    if facts is not None and run.status != "running":
        try:
            current = read_job_context(db, user_id, opportunity_id, today).opportunity
            is_outdated = current != facts
        except NoRequirementsError:
            is_outdated = True
    return {"run": _serialize(run), "is_outdated": is_outdated}


def _output(run: AgentRun, action: str) -> dict | None:
    return next(
        (s.output_json for s in run.steps if s.action == action and s.output_json), None
    )


def _saved_facts(run: AgentRun) -> OpportunityFacts | None:
    saved = _output(run, "analyse")
    return OpportunityInsights.model_validate(saved).facts if saved else None


# --- Starting ------------------------------------------------------------------


def _lock_and_check(db: Session, user_id: int, opportunity_id: int) -> None:
    """Make sure that only one thing at a time runs for a student."""
    # The weaker lock does not block requests that only refer to the student.
    db.query(User.id).filter(User.id == user_id).with_for_update(key_share=True).one()
    get_opportunity_for_user(db, user_id, opportunity_id, for_update=True)
    open_runs = (
        db.query(AgentRun)
        .join(Opportunity, Opportunity.id == AgentRun.opportunity_id)
        .filter(Opportunity.user_id == user_id, _is_open())
        .all()
    )
    if not all([_end_if_stale(run) for run in open_runs]):
        raise AgentsBusyError("Your agents are still working. Wait for them to finish.")


def start_run(
    db: Session,
    user_id: int,
    opportunity_id: int,
    today: date,
    count_attempt: Callable[[str], None],
) -> dict:
    """Record a new run. `perform_run` then does the work."""
    _lock_and_check(db, user_id, opportunity_id)
    # Refuses a job without requirements before anything starts.
    read_job_context(db, user_id, opportunity_id, today)
    count_attempt(str(user_id))
    run = AgentRun(
        opportunity_id=opportunity_id,
        status="running",
        steps=[
            AgentStep(agent=agent, action=action, status="pending")
            for agent, action in PIPELINE
        ],
    )
    db.add(run)
    db.flush()
    started = _serialize(run)
    db.commit()
    return started


def _add_step(
    db: Session,
    user_id: int,
    opportunity_id: int,
    count_attempt: Callable[[str], None],
    build: Callable[[AgentRun], AgentStep],
) -> dict:
    _lock_and_check(db, user_id, opportunity_id)
    run = _latest_run(db, opportunity_id)
    if run is None:
        raise AgentRunNotFoundError("Start the agents for this job first.")
    step = build(run)
    count_attempt(str(user_id))
    # Until the work begins, this is when the student asked for it.
    step.started_at = datetime.now(timezone.utc)
    run.steps.append(step)
    db.flush()
    started = _serialize_step(step)
    db.commit()
    return started


def _find_skill(run: AgentRun, skill_id: int) -> Skill:
    facts = _saved_facts(run)
    for skill in facts.skills if facts else []:
        if skill.skill_id == skill_id:
            return skill
    raise AgentRunNotFoundError("This skill is not part of the run.")


def start_explanation(
    db: Session,
    user_id: int,
    opportunity_id: int,
    skill_id: int,
    question: str | None,
    count_attempt: Callable[[str], None],
) -> dict:
    """Ask the Learning Agent to explain a skill, or to answer a question."""

    def build(run: AgentRun) -> AgentStep:
        _find_skill(run, skill_id)
        return AgentStep(
            agent="learning",
            action="explain",
            status="pending",
            input_json={"skill_id": skill_id, "question": question},
        )

    return _add_step(db, user_id, opportunity_id, count_attempt, build)


def start_question(
    db: Session,
    user_id: int,
    opportunity_id: int,
    skill_id: int,
    count_attempt: Callable[[str], None],
) -> dict:
    """Ask the Interview Agent for one new question."""

    def build(run: AgentRun) -> AgentStep:
        _find_skill(run, skill_id)
        return AgentStep(
            agent="interview",
            action="ask",
            status="pending",
            input_json={"skill_id": skill_id},
        )

    return _add_step(db, user_id, opportunity_id, count_attempt, build)


def start_evaluation(
    db: Session,
    user_id: int,
    opportunity_id: int,
    question_step_id: int,
    answer: str,
    count_attempt: Callable[[str], None],
) -> dict:
    """Give the student's answer to the Interview Agent."""

    def build(run: AgentRun) -> AgentStep:
        asked = next(
            (
                step
                for step in run.steps
                if step.id == question_step_id and step.action == "ask"
            ),
            None,
        )
        if asked is None or not asked.output_json:
            raise AgentRunNotFoundError("This interview question does not exist.")
        if any(
            step.action == "evaluate"
            and step.output_json
            and step.input_json["question_step_id"] == question_step_id
            for step in run.steps
        ):
            raise AlreadyAnsweredError("You already have feedback on this question.")
        return AgentStep(
            agent="interview",
            action="evaluate",
            status="pending",
            input_json={"question_step_id": question_step_id, "answer": answer},
        )

    return _add_step(db, user_id, opportunity_id, count_attempt, build)


# --- Working -------------------------------------------------------------------


class _Worker:
    """Runs steps one by one, and saves how each of them ended."""

    def __init__(self, open_session: Callable[[], Session], model: AgentModel) -> None:
        self.open_session = open_session
        self.model = model

    def run(self, step_id: int, work: Callable[[], BaseModel]) -> BaseModel | None:
        """Do one step. Returns its output, or None when there is none."""
        self._save(step_id, status="running", started_at=datetime.now(timezone.utc))
        self.model.model_name = None
        output, saved, error = None, None, None
        try:
            try:
                output = work()
            except AgentError as exc:
                output, error = exc.partial, exc.code
            if output is not None:
                # Checked once more as a whole, because this is what students see.
                output = type(output).model_validate(output.model_dump(mode="json"))
                saved = output.model_dump(mode="json")
        except Exception as exc:
            # The message could contain the student's text, so only its type is kept.
            logger.error(
                "An agent failed",
                extra={"fields": {"step_id": step_id, "error": type(exc).__name__}},
            )
            output, saved, error = None, None, "error"
        status = "completed" if error is None else "partial" if output else "failed"
        self._save(
            step_id,
            status=status,
            error=error,
            model=self.model.model_name,
            output_json=saved,
            finished_at=datetime.now(timezone.utc),
        )
        return output

    def skip(self, step_id: int) -> None:
        self._save(
            step_id, status="skipped", finished_at=datetime.now(timezone.utc)
        )

    def _save(self, step_id: int, **values) -> None:
        with self.open_session() as db:
            # Changes nothing when the job was deleted in the meantime.
            db.query(AgentStep).filter(
                AgentStep.id == step_id, AgentStep.status.in_(UNFINISHED)
            ).update(values)
            db.commit()


def perform_run(
    run_id: int,
    user_id: int,
    today: date,
    open_session: Callable[[], Session],
    llm: LLMService,
) -> None:
    """Run the four agents in order, in the background."""
    try:
        with open_session() as db:
            run = db.get(AgentRun, run_id)
            if run is None:
                return
            step_ids = [step.id for step in run.steps]
            job = read_job_context(db, user_id, run.opportunity_id, today)
        model = AgentModel(
            llm,
            max_calls=PIPELINE_CALLS,
            seconds=PIPELINE_SECONDS,
        )
        worker = _Worker(open_session, model)
        analyse_id, plan_id, explain_id, ask_id = step_ids

        insights = worker.run(
            analyse_id, lambda: opportunity.run(job.opportunity, model)
        ) or OpportunityInsights(facts=job.opportunity)
        plan = worker.run(plan_id, lambda: planning.run(job.plan, insights, model))

        skill = _first_skill(insights, plan)
        if skill is None:
            # No requirement is linked to a skill, so there is nothing to teach.
            worker.skip(explain_id)
            worker.skip(ask_id)
            return
        with open_session() as db:
            sources = read_sources(db, user_id, skill)
            practised = read_practised_questions(db, user_id)
            previously_asked = read_asked_questions(db, user_id, skill.skill_id)
        title = job.opportunity.title
        worker.run(
            explain_id,
            lambda: learning.run(
                add_references(
                    LearningRequest(skill=skill, job_title=title, sources=sources),
                    get_retriever(),
                ),
                model,
            ),
        )
        worker.run(
            ask_id,
            lambda: interview.next_question(
                InterviewRequest(
                    job_title=title,
                    skill=skill,
                    topic=skill.topics[len(previously_asked) % len(skill.topics)],
                    notes=sources,
                    previously_asked=previously_asked,
                    practised=practised,
                ),
                model,
            ),
        )
    except Exception as exc:
        logger.error(
            "An agent run failed",
            extra={"fields": {"run_id": run_id, "error": type(exc).__name__}},
        )
    finally:
        _close_run(open_session, run_id, "error")


def _first_skill(insights: OpportunityInsights, plan: Plan | None) -> Skill | None:
    """Start with the plan's first skill, or the first one still to prove."""
    skills = insights.facts.skills
    planned = next((t.skill_id for t in plan.tasks if t.skill_id), None) if plan else None
    return next(
        (skill for skill in skills if skill.skill_id == planned),
        skills[0] if skills else None,
    )


def _close_run(open_session: Callable[[], Session], run_id: int, error: str) -> None:
    """End a run, including any step that was never reached."""
    with open_session() as db:
        run = db.get(AgentRun, run_id)
        if run is not None:
            _end_run(run, error)
            db.commit()


def _end_run(run: AgentRun, error: str) -> None:
    """Fail what is unfinished, and work out how the run ended from its steps."""
    now = datetime.now(timezone.utc)
    for step in run.steps:
        if step.status in UNFINISHED:
            step.status, step.error, step.finished_at = "failed", error, now
    if run.status != "running":
        # It ended before. Only a later question of the student was still open.
        return
    first = run.steps[: len(PIPELINE)]
    if all(step.status in ("completed", "skipped") for step in first):
        run.status = "completed"
    elif any(step.output_json for step in first):
        run.status = "partial"
    else:
        run.status = "failed"
    run.finished_at = now


def _is_open():
    """Select runs that did not end, or that have a step that did not."""
    return or_(
        AgentRun.status == "running",
        AgentRun.steps.any(AgentStep.status.in_(UNFINISHED)),
    )


def _end_if_stale(run: AgentRun) -> bool:
    """End a run whose work stopped without a trace. Returns whether it did."""
    if run.status != "running" and not any(s.status in UNFINISHED for s in run.steps):
        return False
    moments = [run.created_at]
    for step in run.steps:
        moments += [m for m in (step.started_at, step.finished_at) if m]
    # SQLite returns times without a zone. They are in UTC.
    latest = max(m if m.tzinfo else m.replace(tzinfo=timezone.utc) for m in moments)
    if datetime.now(timezone.utc) - latest < STALE_AFTER:
        return False
    _end_run(run, "interrupted")
    return True


def perform_step(
    step_id: int,
    user_id: int,
    open_session: Callable[[], Session],
    llm: LLMService,
) -> None:
    """Do one step that the student asked for after a run."""
    model = AgentModel(llm, max_calls=STEP_CALLS, seconds=STEP_SECONDS)
    worker = _Worker(open_session, model)

    def work() -> BaseModel:
        with open_session() as db:
            task = _prepare(db, user_id, db.get(AgentStep, step_id))
        return task(model)

    worker.run(step_id, work)


def _prepare(
    db: Session, user_id: int, step: AgentStep
) -> Callable[[AgentModel], BaseModel]:
    """Read what the agent needs, so that no connection stays open after it."""
    run, request = step.run, step.input_json
    title = _saved_facts(run).title
    if step.action == "evaluate":
        asked = next(s for s in run.steps if s.id == request["question_step_id"])
        work = AnswerToCheck(
            question_step_id=asked.id,
            question=InterviewQuestion.model_validate(asked.output_json),
            answer=request["answer"],
        )
        return lambda model: interview.evaluate(work, model)

    skill = _find_skill(run, request["skill_id"])
    same_skill = [
        s.output_json
        for s in run.steps
        if s.action == step.action
        and s.output_json
        and s.output_json["skill_id"] == skill.skill_id
    ]
    if step.action == "ask":
        current_asked = [output["question"] for output in same_skill]
        prior_asked = [
            q
            for q in read_asked_questions(db, user_id, skill.skill_id)
            if q not in current_asked
        ]
        ask = InterviewRequest(
            job_title=title,
            skill=skill,
            # Goes through the topics in turn across current & prior attempts.
            topic=skill.topics[(len(same_skill) + len(prior_asked)) % len(skill.topics)],
            notes=read_sources(db, user_id, skill),
            asked=current_asked,
            previously_asked=prior_asked,
            practised=read_practised_questions(db, user_id),
        )
        return lambda model: interview.next_question(ask, model)

    explain = LearningRequest(
        skill=skill,
        job_title=title,
        sources=(
            [describe_skill(skill)]
            if request["question"]
            else read_sources(db, user_id, skill)
        ),
        notes=read_tutor_notes(db, user_id, skill),
        question=request["question"],
        earlier=[
            LearningTurn(
                question=output["question"] or f"Explain {skill.name}.",
                answer=output["explanation"][:MAX_EARLIER_TEXT],
            )
            for output in same_skill
            if output["explanation"]
        ][-MAX_EARLIER_TURNS:],
    )
    return lambda model: learning.run(add_references(explain, get_retriever()), model)


def fail_interrupted(db: Session) -> None:
    """Close what a restart cut off, so the student can try again.

    Correct for one backend process, which is how Growwise runs.
    """
    for run in db.query(AgentRun).filter(_is_open()).all():
        _end_run(run, "interrupted")
    db.commit()
