"""Interview Agent: asks one question, then checks the answer against a rubric.

The model writes the question with four facts that answer it. Each fact has its own
part to play, such as a mistake and what it causes, because a small model otherwise
says one thing in several ways. The model then checks each fact on its own, which
finds many wrong ones but not all. Three facts that passed and do not repeat each
other become the key points. When there are no three, the model gets the whole task
again with the reason. After the last try there is no question.

Later the model judges one point at a time. Points are added up by `_rubric`, never
by the model. A small model is easily convinced, so it only sees the sentence closest
to the point, and that sentence must share some of the point's words. This is
practice: nothing here reaches the skill profile.
"""

import re
from typing import Literal

from pydantic import BaseModel, create_model

from app.services.agents.contracts import (
    AnswerToCheck,
    CheckedPoint,
    InterviewFeedback,
    InterviewQuestion,
    InterviewRequest,
    RubricResult,
)
from app.services.agents.model import (
    ATTEMPTS,
    AdviceText,
    AgentError,
    AgentModel,
    Prose,
)
from app.services.agents.words import key_words, shared_words

VERSION = "interview-5"
FACT_VERSION = "interview-fact-1"
COMPARE_VERSION = "interview-compare-1"
CHECK_VERSION = "interview-check-2"
ADVICE_VERSION = "interview-advice-2"

KEY_POINTS = 3
# Taken in turn, so that questions differ: what to ask about, and the part that each
# fact plays. The earlier questions are not given to the model, because a small one
# then repeats them. They are compared afterwards.
ANGLES = (
    (
        "what it is, how it works and when it helps",
        {
            "definition": "what it is, without its advantages",
            "how_it_works": "what happens step by step when it is used",
            "benefit": "one advantage for the users or the developers",
            "limit": "one situation where it does not help",
        },
    ),
    (
        "when to use it, why, and what it costs",
        {
            "when": "a situation where a developer needs it",
            "why": "the problem it solves there",
            "cost": "one disadvantage of it",
            "when_not": "a situation where it is the wrong choice",
        },
    ),
    (
        "a common mistake with it, what that causes and how to avoid it",
        {
            "mistake": "what developers often do wrong",
            "effect": "what goes wrong because of that",
            "solution": "what to do instead",
            "check": "how to notice or test that it is right",
        },
    ),
)
# How many angles the agent tries, each with ATTEMPTS tries, before it gives up and
# says so. Some topics simply do not give four good facts for one angle.
MAX_ANGLES = 2
# Each try writes four facts. They are checked, and make six pairs to compare.
CALLS_TO_ASK = MAX_ANGLES * ATTEMPTS * (1 + 4 + 6)
# One check for each key point, and one for the advice.
CALLS_TO_EVALUATE = ATTEMPTS * (KEY_POINTS + 1)
# How much of a key point's wording a sentence must share to count. Chosen on 51
# examples. `evaluation/interview_benchmark.py` measures it on others.
MIN_SHARED_WORDS = 0.25
# Two questions with more of the same words than this count as the same.
MAX_SAME_QUESTION = 0.8
# The same for key points. Between these two limits the model compares them, and
# below them they are different. Chosen on the pairs in `agent_cases_dev.json`.
MAX_SAME_POINT = 0.5
MIN_SAME_POINT = 0.2
MIN_DETAIL_WORDS = 25

INSTRUCTIONS = (
    "You interview students for junior software jobs. You ask one clear question "
    "that can be answered in 3 to 6 spoken sentences, without writing code."
)
FACT_INSTRUCTIONS = (
    "You check statements for a computer science textbook. Reply correct or wrong."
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


class _FactCheck(BaseModel):
    verdict: Literal["correct", "wrong"]


class _Comparison(BaseModel):
    relation: Literal["same_fact", "different_facts"]


def ask(request: InterviewRequest, model: AgentModel) -> InterviewQuestion:
    """Write a new question on the topic, with the key points of a good answer.

    Raises `AgentError` when no try passed the checks. There is no stock question to
    fall back on, so the student always sees that it failed.
    """
    for place in range(MAX_ANGLES):
        angle, parts = ANGLES[(len(request.asked) + place) % len(ANGLES)]
        try:
            return _ask_about(request, angle, parts, model)
        except AgentError as exc:
            if exc.code != "invalid_output":
                raise
    raise AgentError("invalid_output")


def _ask_about(
    request: InterviewRequest, angle: str, parts: dict[str, str], model: AgentModel
) -> InterviewQuestion:
    notes = "\n".join(f"- {note.text}" for note in request.notes)
    wanted = "\n".join(f"{part}: {meaning}." for part, meaning in parts.items())
    key_points: list[str] = []

    def find_problem(written: BaseModel) -> str | None:
        problem = _find_problem(request, written.question)
        if problem is None:
            facts = [_first_sentence(getattr(written, part)) for part in parts]
            subject = f"{request.topic} in {request.skill.name}"
            # A mistake describes what is wrong, so it cannot be checked like a fact.
            if "mistake" not in parts and not is_correct(subject, facts[0], model):
                return f'This is wrong: "{facts[0]}"'
            others = [fact for fact in facts[1:] if is_correct(subject, fact, model)]
            key_points[:] = _choose_different(
                written.question, facts[0], others, model
            )
            if not key_points:
                problem = (
                    "Some sentences were wrong or repeated each other. Each must be "
                    "true and say something new."
                )
        return problem

    written = model.ask(
        task="interview_question",
        version=VERSION,
        instructions=INSTRUCTIONS,
        prompt=(
            f"Job: {request.job_title}. Skill: {request.skill.name}. "
            f"Topic: {request.topic}.\nNotes:\n{notes}\n\n"
            f"Choose one idea from {request.topic} in {request.skill.name}. Write:\n"
            f"question: one short question about {angle}. Name the idea in it.\n"
            "Then the four parts of a good answer. Each is one true sentence of 6 to "
            f"15 words about that idea, and says something new:\n{wanted}"
        ),
        answer=create_model(
            "QuestionWithFacts",
            question=(Prose, ...),
            **{part: (Prose, ...) for part in parts},
        ),
        max_tokens=350,
        temperature=0.5,
        find_problem=find_problem,
    )
    return InterviewQuestion(
        skill_id=request.skill.skill_id,
        skill_name=request.skill.name,
        topic=request.topic,
        question=written.question,
        key_points=key_points,
    )


def _choose_different(
    question: str, first: str, others: list[str], model: AgentModel
) -> list[str]:
    """Return three facts that do not repeat each other, or nothing.

    The first one is what the question asks about, so it is always kept.
    """
    chosen = [first]
    for fact in others:
        if len(chosen) < KEY_POINTS and not any(
            is_same_point(question, kept, fact, model) for kept in chosen
        ):
            chosen.append(fact)
    return chosen if len(chosen) == KEY_POINTS else []


def is_correct(subject: str, fact: str, model: AgentModel) -> bool:
    """Ask the model to check one fact. It misses some mistakes."""
    checked = model.ask(
        task="interview_fact",
        version=FACT_VERSION,
        instructions=FACT_INSTRUCTIONS,
        prompt=f"Subject: {subject}. Statement: {fact}",
        answer=_FactCheck,
        max_tokens=20,
        temperature=0,
        attempts=1,
    )
    return checked.verdict == "correct"


def _find_problem(request: InterviewRequest, question: str) -> str | None:
    """Say why a question cannot be used, or return None."""
    if not question.endswith("?"):
        return "The question must end with a question mark."
    if any(shared_words(old, question) > MAX_SAME_QUESTION for old in request.asked):
        return "Ask about something different from the earlier questions."
    skill = request.skill
    known = [request.topic, skill.name, *(note.text for note in request.notes)]
    if not key_words(" ".join(known)) & key_words(question):
        return f"The question must be about {request.topic} in {skill.name}."
    return None


def _first_sentence(text: str) -> str:
    """Keep one idea for each key point, even when the model wrote more."""
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[0]


def is_same_point(question: str, first: str, second: str, model: AgentModel) -> bool:
    """Return whether a student who says one key point has also said the other."""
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
