"""Interview Agent: asks one question, then checks the answer against a rubric.

The model writes the question with three key points, and later judges one point at
a time. Points are added up by `_rubric`, never by the model. A small model is
easily convinced, so it only sees the sentence closest to the point, and that
sentence must share some of the point's words. This is practice: nothing here reaches the skill profile.
"""

import re
from itertools import combinations
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, create_model

from app.services.agents.contracts import (
    AnswerToCheck,
    CheckedPoint,
    InterviewFeedback,
    InterviewQuestion,
    InterviewRequest,
    RubricResult,
)
from app.services.agents.model import AdviceText, AgentError, AgentModel, Prose
from app.services.agents.words import shared_words

VERSION = "interview-4"
CHECK_VERSION = "interview-check-2"
ADVICE_VERSION = "interview-advice-2"

KEY_POINTS = 3
# Taken in turn, so that questions differ. The earlier questions are not given to
# the model, because a small one then repeats them. They are compared afterwards.
ANGLES = (
    "the difference between two ideas in it",
    "why and when a developer uses it",
    "a common mistake or problem with it, and how to avoid it",
)
# One call for each key point, and one for the advice.
CALLS_TO_EVALUATE = KEY_POINTS + 1
# How much of a key point's wording a sentence must share to count. Chosen on 51
# examples. `evaluation/interview_benchmark.py` measures it on others.
MIN_SHARED_WORDS = 0.25
# Two texts with more of the same words than this count as the same.
MAX_SAME_TEXT = 0.8
MIN_DETAIL_WORDS = 25

INSTRUCTIONS = (
    "You interview students for junior software jobs. You ask one clear question "
    "that can be answered in 3 to 6 spoken sentences, without writing code."
)
CHECK_INSTRUCTIONS = (
    "You check if a student's answer contains an idea. Simple or different words "
    "are fine. Reply same_idea only if the student's own words say it. Reply "
    "opposite if they say something that contradicts it. Reply missing if they do "
    "not talk about it.\nExamples\n"
    "Idea: A queue delivers the oldest item first. Answer: What goes in first "
    "comes out first. -> same_idea\n"
    "Idea: A queue delivers the oldest item first. Answer: The newest item comes "
    "out first. -> opposite\n"
    "Idea: A queue delivers the oldest item first. Answer: Queues are useful in "
    "many apps. -> missing"
)
ADVICE_INSTRUCTIONS = (
    "You coach students for software interviews in short, simple English. Be kind "
    "and concrete. Never mention scores or the chance of getting the job."
)

_REASON = re.compile(
    r"\b(because|since|so that|therefore|which means|that is why|for example|"
    r"for instance|such as|e\.g\.)",
    re.I,
)


_SENTENCE_END = re.compile(
    r"(?<=[.!?;])\s+|\n+|,\s+(?:and|but|so|because)\s+|\s+but\s+"
)


class _Check(BaseModel):
    result: Literal["same_idea", "opposite", "missing"]


class _Advice(BaseModel):
    advice: AdviceText


def ask(request: InterviewRequest, model: AgentModel) -> InterviewQuestion:
    """Write a new question on the topic, with the key points of a good answer."""

    def is_new_question(text: str) -> str:
        if not text.endswith("?"):
            raise ValueError("end the question with a question mark")
        if any(shared_words(old, text) > MAX_SAME_TEXT for old in request.asked):
            raise ValueError("ask about something different from the earlier questions")
        return text

    def are_different(points: list[str]) -> list[str]:
        if any(
            max(shared_words(a, b), shared_words(b, a)) > MAX_SAME_TEXT
            for a, b in combinations(points, 2)
        ):
            raise ValueError("the key points must all be different")
        return points

    answer_type = create_model(
        "QuestionWithKeyPoints",
        question=(Annotated[Prose, AfterValidator(is_new_question)], ...),
        key_points=(
            Annotated[
                list[Prose],
                Field(min_length=KEY_POINTS, max_length=KEY_POINTS),
                AfterValidator(are_different),
            ],
            ...,
        ),
    )
    notes = "\n".join(f"- {note.text}" for note in request.notes)
    written = model.ask(
        task="interview_question",
        version=VERSION,
        instructions=INSTRUCTIONS,
        prompt=(
            f"Job: {request.job_title}. Skill: {request.skill.name}. "
            f"Topic: {request.topic}.\nNotes:\n{notes}\n\nWrite:\n"
            f"question: one short question on {request.topic} in "
            f"{request.skill.name}, about "
            f"{ANGLES[len(request.asked) % len(ANGLES)]}.\n"
            "key_points: three different, true facts that answer the question. Each "
            "is one full sentence of 6 to 15 words."
        ),
        answer=answer_type,
        max_tokens=250,
        temperature=0.5,
    )
    return InterviewQuestion(
        skill_id=request.skill.skill_id,
        skill_name=request.skill.name,
        topic=request.topic,
        question=written.question,
        key_points=written.key_points,
    )


def evaluate(work: AnswerToCheck, model: AgentModel) -> InterviewFeedback:
    """Check each key point, add up the rubric, then ask for advice."""
    points = [
        CheckedPoint(text=text, is_covered=is_covered(text, work.answer, model))
        for text in work.question.key_points
    ]
    missing = [point.text for point in points if not point.is_covered]
    rubric = _rubric(points, work.answer)
    feedback = InterviewFeedback(
        question_step_id=work.question_step_id,
        points=points,
        rubric=rubric,
        strengths=[
            *(f"Found in your answer: {point.text}" for point in points if point.is_covered),
            *(
                item.explanation
                for item in rubric
                if item.judged_by == "rule" and item.points == item.maximum
            ),
        ],
        missing_concepts=missing,
    )
    try:
        written = model.ask(
            task="interview_advice",
            version=ADVICE_VERSION,
            instructions=ADVICE_INSTRUCTIONS,
            prompt=(
                f"Question: {work.question.question}\nStudent's answer: {work.answer}\n"
                + (
                    "Ideas to add:\n"
                    + "\n".join(f"- {text}" for text in missing)
                    + "\n\nIn 2 sentences, tell the student which of these ideas to add "
                    "first, and where in the answer to say it. Add no other facts."
                    if missing
                    else "\nThe answer has every key idea. In 2 sentences, tell the "
                    "student how to make it stronger, for example with an experience."
                )
            ),
            answer=_Advice,
            max_tokens=150,
            temperature=0,
        )
    except AgentError as exc:
        exc.partial = feedback
        raise
    return feedback.model_copy(update={"advice": written.advice})


def is_covered(point: str, answer: str, model: AgentModel) -> bool:
    """Return whether the answer says the key point."""
    sentences = [part.strip() for part in _SENTENCE_END.split(answer) if part.strip()]
    closest = max(sentences, key=lambda part: shared_words(point, part), default="")
    if shared_words(point, closest) < MIN_SHARED_WORDS:
        # The model would often say yes here, so it is not asked.
        return False
    checked = model.ask(
        task="interview_check",
        version=CHECK_VERSION,
        instructions=CHECK_INSTRUCTIONS,
        prompt=f"Idea: {point}\nAnswer: {closest}",
        answer=_Check,
        max_tokens=30,
        temperature=0,
    )
    return checked.result == "same_idea"


def _rubric(points: list[CheckedPoint], answer: str) -> list[RubricResult]:
    covered = sum(point.is_covered for point in points)
    has_reason = bool(_REASON.search(answer))
    has_detail = len(answer.split()) >= MIN_DETAIL_WORDS
    return [
        RubricResult(
            criterion="Key ideas",
            points=covered,
            maximum=len(points),
            explanation=f"{covered} of {len(points)} key ideas were found.",
            judged_by="ai",
        ),
        RubricResult(
            criterion="Reason or example",
            points=int(has_reason),
            maximum=1,
            explanation=(
                "You gave a reason or an example."
                if has_reason
                else "Add a reason or an example, with words such as "
                '"because" or "for example".'
            ),
            judged_by="rule",
        ),
        RubricResult(
            criterion="Enough detail",
            points=int(has_detail),
            maximum=1,
            explanation=(
                "You gave enough detail to judge."
                if has_detail
                else f"Write at least {MIN_DETAIL_WORDS} words, as you would speak."
            ),
            judged_by="rule",
        ),
    ]
