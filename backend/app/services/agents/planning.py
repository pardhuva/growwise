"""Planning Agent: turns the plan's steps into things to do.

Growwise's planner decides which skills come first, how long they take and when.
The agent suggests activities for the first steps. It cannot add, drop, reorder
or move a step, because `build_tasks` fixes all of that before it is asked.
"""

from typing import Literal

from pydantic import Field, create_model

from app.services.agents.contracts import (
    Activity,
    OpportunityInsights,
    Plan,
    PlanFacts,
    StudyStep,
    Task,
)
from app.services.agents.model import AdviceText, AgentError, AgentModel

VERSION = "planning-3"
# More would take too long to write on a CPU. The rest keep their topics.
MAX_DETAILED_STEPS = 2

INSTRUCTIONS = (
    "You suggest study activities to students in short, simple English. Each "
    "activity is one concrete thing to do alone on a laptop. Never mention "
    "scores, dates or how long it takes."
)


def build_tasks(facts: PlanFacts) -> list[Task]:
    """List what to do, in order, from the rules alone."""
    tasks: list[Task] = []

    def add(**values) -> None:
        tasks.append(Task(priority=len(tasks) + 1, **values))

    if facts.skills_to_assess:
        names = ", ".join(facts.skills_to_assess)
        if facts.can_assess:
            add(
                kind="assess",
                title=f"Take an assessment on {names}",
                reason="Growwise has too little evidence to say if these are gaps.",
            )
        else:
            add(
                kind="check",
                title=f"Check {names} yourself",
                reason="These are not verified, and no new questions are left.",
            )
    for step in facts.steps:
        add(
            kind="study",
            title=f"Study {step.skill_name}",
            skill_id=step.skill_id,
            minutes=step.minutes,
            starts_on=step.starts_on,
            ends_on=step.ends_on,
            fits=step.fits,
            reason=f"Your answers show a gap, and this job marks it as {step.importance}.",
        )
    for text in facts.uncovered_requirements:
        add(
            kind="check",
            title=text,
            reason="Growwise has no questions on this, so prepare for it yourself.",
        )
    return tasks


def run(facts: PlanFacts, insights: OpportunityInsights, model: AgentModel) -> Plan:
    """Add advice and activities to the first study tasks."""
    plan = Plan(facts=facts, tasks=build_tasks(facts))
    study_tasks = [task for task in plan.tasks if task.kind == "study"]
    why = {note.skill_id: note.why_it_matters for note in insights.focus}
    # One call for each step: shorter answers, and a failure keeps the others.
    for step, task in zip(facts.steps[:MAX_DETAILED_STEPS], study_tasks):
        try:
            _suggest(step, task, insights.facts.title, why.get(step.skill_id), model)
        except AgentError as exc:
            exc.partial = plan
            raise
    return plan


def _suggest(
    step: StudyStep, task: Task, job_title: str, why: str | None, model: AgentModel
) -> None:
    # With the skill in front, so that Docker layers are not drawing layers.
    topics = tuple(f"{step.skill_name}: {topic}" for topic in step.topics)
    activity = create_model(
        "StudyActivity",
        topic=(Literal[topics], ...),
        kind=(Literal["read", "practise", "build", "explain"], ...),
        text=(AdviceText, ...),
    )
    written = model.ask(
        task="planning",
        version=VERSION,
        instructions=INSTRUCTIONS,
        prompt=(
            f"A student prepares for this job: {job_title}.\n"
            f"Skill to study: {step.skill_name}, in software. {step.about or ''}\n"
            f"Topics: {'; '.join(topics)}.\n"
            + (f"In this job: {why}\n" if why else "")
            + "\nWrite:\nactivities: two different things to do, one sentence each.\n"
            "advice: one sentence on how to study this skill."
        ),
        answer=create_model(
            "StudyActivities",
            activities=(list[activity], Field(min_length=2, max_length=2)),
            advice=(AdviceText, ...),
        ),
        max_tokens=250,
    )
    task.advice = written.advice
    task.activities = [
        Activity(
            kind=item.kind,
            topic=item.topic.removeprefix(f"{step.skill_name}: "),
            text=item.text,
        )
        for item in written.activities
    ]
