"""Interview Agent: asks one question, then checks the answer against a rubric.

Questions with checked key points come first. When none is left, the model writes
the question with three key points. It later judges one point of an answer at a time.
Points are added up by `_rubric`, never by the model. A small model is easily
convinced, so it only sees the sentence closest to the point, and that sentence must
share some of the point's words. This is practice: nothing here reaches the skill
profile.

`ask` is the version that was measured as "old" in `evaluation/results`. A later one
checked each key point, and gave fewer usable questions in four times the time.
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
from app.services.agents.interview_questions import CHECKED_QUESTIONS
from app.services.agents.model import (
    ATTEMPTS,
    AdviceText,
    AgentError,
    AgentModel,
    Prose,
)
from app.services.agents.words import shared_words

VERSION = "interview-4"
COMPARE_VERSION = "interview-compare-1"
CHECK_VERSION = "interview-check-2"
ADVICE_VERSION = "interview-advice-2"

KEY_POINTS = 3
# A generated question must differ from this many of the latest ones.
MAX_ASKED = 5
# Taken in turn, so that questions differ. The earlier questions are not given to
# the model, because a small one then repeats them. They are compared afterwards.
ANGLES = (
    "the difference between two ideas in it",
    "why and when a developer uses it",
    "a common mistake or problem with it, and how to avoid it",
)
# `LLMService` may repair the output of this one call.
CALLS_TO_ASK = 1
# One check for each key point, and one for the advice.
CALLS_TO_EVALUATE = ATTEMPTS * (KEY_POINTS + 1)
# How much of a key point's wording a sentence must share to count. Chosen on 51
# examples. `evaluation/interview_benchmark.py` measures it on others.
MIN_SHARED_WORDS = 0.25
# Two texts with more of the same words than this count as the same.
MAX_SAME_TEXT = 0.8
# Only for `is_same_point`. Between these two the model compares the key points.
# Chosen on the pairs in `agent_cases_dev.json`.
MAX_SAME_POINT = 0.5
MIN_SAME_POINT = 0.2
MIN_DETAIL_WORDS = 25

INSTRUCTIONS = (
    "You interview students for junior software jobs. You ask one clear question "
    "that can be answered in 3 to 6 spoken sentences, without writing code."
)
COMPARE_INSTRUCTIONS = (
    "You compare two sentences that answer an interview question. Reply same_fact if "
    "a student who says one has also said the other. Reply different_facts if each "
    "adds its own information.\nExamples\n"
    "A: A stack returns the newest item first. B: The last item added comes out "
    "first. -> same_fact\n"
    "A: A stack returns the newest item first. B: Function calls are kept on a "
    "stack. -> different_facts\n"
    "A: Tests find mistakes early. B: Running tests takes time. -> different_facts\n"
    "A: Tests find mistakes early. B: Bugs are noticed sooner with tests. -> same_fact"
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


class _Comparison(BaseModel):
    relation: Literal["same_fact", "different_facts"]


def next_question(request: InterviewRequest, model: AgentModel) -> InterviewQuestion:
    """Return an unseen checked question, generate a fresh one, or repeat explicitly.

    1. Prefer checked questions for this skill never asked or answered by this student.
    2. Once all checked questions have been seen, try asking the model for a new
       question that avoids recent questions.
    3. If the model cannot generate one (offline/error), repeat the least-recently-used
       checked question with `is_repeated=True` and an explicit `repeat_reason`.
    """
    all_checked = [
        checked
        for checked in CHECKED_QUESTIONS
        if checked.skill == request.skill.name
    ]
    seen_before = (
        set(request.asked)
        | set(request.previously_asked)
        | set(request.practised)
    )
    unseen_checked = [
        checked for checked in all_checked if checked.question not in seen_before
    ]
    if unseen_checked:
        chosen = unseen_checked[0]
        return InterviewQuestion(
            skill_id=request.skill.skill_id,
            skill_name=request.skill.name,
            topic=chosen.topic,
            question=chosen.question,
            key_points=list(chosen.key_points),
            source=chosen.source,
            is_repeated=False,
            repeat_reason=None,
        )

    combined_asked = [*request.previously_asked, *request.asked][-MAX_ASKED:]
    try:
        return ask(request.model_copy(update={"asked": combined_asked}), model)
    except AgentError:
        if not all_checked:
            raise

    # Pool exhausted and model fallback unavailable: repeat cleanly with disclosure.
    in_session_left = [
        checked for checked in all_checked if checked.question not in request.asked
    ]
    if in_session_left:
        prior_rank = {q: idx for idx, q in enumerate(request.previously_asked)}
        chosen = min(
            in_session_left,
            key=lambda item: (
                item.question in request.practised,
                prior_rank.get(item.question, len(prior_rank)),
            ),
        )
        reason = (
            "All curated questions for this skill were seen in earlier sessions; "
            "repeating the least-recent question."
        )
    else:
        session_rank = {q: idx for idx, q in enumerate(request.asked)}
        chosen = min(
            all_checked,
            key=lambda item: session_rank.get(item.question, len(session_rank)),
        )
        reason = (
            "All available questions for this skill have been used in this session; "
            "repeating an earlier question."
        )

    return InterviewQuestion(
        skill_id=request.skill.skill_id,
        skill_name=request.skill.name,
        topic=chosen.topic,
        question=chosen.question,
        key_points=list(chosen.key_points),
        source=chosen.source,
        is_repeated=True,
        repeat_reason=reason,
    )


def ask(request: InterviewRequest, model: AgentModel) -> InterviewQuestion:
    """Write a new question on the topic, with the key points of a good answer.

    Raises `AgentError` when the repaired output is invalid too. Nothing is made up.
    """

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
        attempts=1,
        repair=True,
    )
    return InterviewQuestion(
        skill_id=request.skill.skill_id,
        skill_name=request.skill.name,
        topic=request.topic,
        question=written.question,
        key_points=written.key_points,
    )


def is_same_point(question: str, first: str, second: str, model: AgentModel) -> bool:
    """Return whether a student who says one key point has also said the other.

    `ask` does not use this. It finds more repeated key points than the word rule
    there, but the repair only sees the refused text and tends to repeat it, so each
    one found would probably become a question that fails. Only `agent_benchmark`
    uses it.
    """
    shared = max(shared_words(first, second), shared_words(second, first))
    if shared > MAX_SAME_POINT:
        return True
    if shared < MIN_SAME_POINT:
        return False
    compared = model.ask(
        task="interview_compare",
        version=COMPARE_VERSION,
        instructions=COMPARE_INSTRUCTIONS,
        prompt=f"Question: {question}\nA: {first}\nB: {second}",
        answer=_Comparison,
        max_tokens=20,
        temperature=0,
        attempts=1,
    )
    return compared.relation == "same_fact"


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
