"""Learning Agent: explains a skill, and answers the student's questions about it.

Growwise has no library of articles and no semantic search. What it has are short
descriptions, and the explanations of questions the student already answered.
Those are shown word for word. The model's own text is always kept apart.
"""

from pydantic import BaseModel

from app.services.agents.contracts import LearningRequest, Lesson
from app.services.agents.model import AgentError, AgentModel, Prose

VERSION = "learning-2"

INSTRUCTIONS = (
    "You are a patient tutor for students who prepare for backend jobs. Explain "
    "in short, simple English, with one small example. Agree with the notes. If a "
    "question is not about software, say that you can only help with the skill. "
    "If you are not sure, say so."
)


class Explanation(BaseModel):
    explanation: Prose


def run(request: LearningRequest, model: AgentModel) -> Lesson:
    """Explain the skill, or answer the question about it."""
    lesson = Lesson(
        skill_id=request.skill.skill_id,
        skill_name=request.skill.name,
        question=request.question,
        sources=request.sources,
    )
    notes = "\n".join(f"- {source.title}: {source.text}" for source in request.sources)
    earlier = "\n".join(
        f"Student: {turn.question}\nTutor: {turn.answer}" for turn in request.earlier
    )
    task = (
        f"The student asks: {request.question}\nAnswer only this question, in 3 to 5 "
        "sentences. Do not repeat what you said before."
        if request.question
        else (
            f"Explain the idea behind {request.skill.topics[0]} in "
            f"{request.skill.name} to a beginner, in 4 to 6 sentences."
        )
    )
    prompt = (
        f"Skill: {request.skill.name}. Job: {request.job_title}.\n"
        f"Notes:\n{notes}\n\n"
        + (f"Conversation so far:\n{earlier}\n\n" if earlier else "")
        + task
    )
    try:
        answer = model.ask(
            task="learning",
            version=VERSION,
            instructions=INSTRUCTIONS,
            prompt=prompt,
            answer=Explanation,
            max_tokens=350,
        )
    except AgentError as exc:
        # The sources are still worth reading without the model's explanation.
        exc.partial = lesson
        raise
    return lesson.model_copy(update={"explanation": answer.explanation})
