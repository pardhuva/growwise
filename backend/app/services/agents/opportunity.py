"""Opportunity Intelligence Agent: explains what the job needs from the student.

Growwise's rules decide what is met, a gap, unverified or unmapped. The agent
describes the job in plain words, and says why each focus skill matters in it.
"""

from pydantic import create_model

from app.services.agents.contracts import (
    FocusNote,
    OpportunityFacts,
    OpportunityInsights,
)
from app.services.agents.model import AdviceText, AgentError, AgentModel

VERSION = "opportunity-1"
MAX_FOCUS_SKILLS = 3

INSTRUCTIONS = (
    "You explain jobs to students in short, simple English. Use only the given "
    "requirements. Never judge the student, and never mention scores, levels or "
    "the chance of getting the job."
)


def run(facts: OpportunityFacts, model: AgentModel) -> OpportunityInsights:
    """Add a summary and one note for each focus skill to the facts."""
    try:
        return _explain(facts, model)
    except AgentError as exc:
        exc.partial = OpportunityInsights(facts=facts)
        raise


def _explain(facts: OpportunityFacts, model: AgentModel) -> OpportunityInsights:
    focus = facts.skills[:MAX_FOCUS_SKILLS]
    # One named field for each skill, so none can be left out or made up.
    answer_type = create_model(
        "JobNotes",
        summary=(AdviceText, ...),
        **{f"skill_{n}": (AdviceText, ...) for n, _ in enumerate(focus, 1)},
    )
    requirements = "\n".join(
        f"- {item.text} ({item.importance})" for item in facts.findings
    )
    wanted = "\n".join(
        f"skill_{n}: one sentence on what a {facts.title} does with {skill.name} at "
        f"work. It is needed for: {'; '.join(skill.needed_for)}."
        for n, skill in enumerate(focus, 1)
    )
    notes = model.ask(
        task="opportunity",
        version=VERSION,
        instructions=INSTRUCTIONS,
        prompt=(
            f"Job title: {facts.title}\nRequirements:\n{requirements}\n\n"
            f"Write:\nsummary: two sentences on what this job asks for overall.\n{wanted}"
        ),
        answer=answer_type,
        max_tokens=350,
    )
    return OpportunityInsights(
        facts=facts,
        summary=notes.summary,
        focus=[
            FocusNote(
                skill_id=skill.skill_id,
                skill_name=skill.name,
                why_it_matters=getattr(notes, f"skill_{n}"),
            )
            for n, skill in enumerate(focus, 1)
        ],
    )
