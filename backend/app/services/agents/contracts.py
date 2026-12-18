"""What the agents receive and return. Every output is checked against these."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SkillStatus = Literal["met", "gap", "unverified"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Opportunity Intelligence ----------------------------------------------


class Skill(Contract):
    skill_id: int
    name: str
    # One sentence from the catalog, so the model knows which meaning is meant.
    about: str | None = None
    status: SkillStatus
    topics: list[str] = Field(min_length=1)
    # The requirements that need it, so one skill can matter more than once.
    needed_for: list[str]


class Finding(Contract):
    """One requirement the student confirmed, and what is known about it."""

    requirement_id: int
    text: str
    kind: str
    importance: Literal["required", "preferred"]
    status: Literal["met", "gap", "unverified", "unmapped"]
    # False for a degree or years of experience, which Growwise cannot test.
    is_checkable: bool
    skill_match: Literal["all", "any"]
    skills: list[str]


class OpportunityFacts(Contract):
    """Worked out by Growwise's rules. The agent adds nothing to these."""

    title: str
    state: str
    coverage_percentage: float | None
    readiness_percentage: float | None
    findings: list[Finding] = Field(min_length=1)
    # In the order to work on them: proven gaps, then unverified, then met.
    skills: list[Skill]


class FocusNote(Contract):
    skill_id: int
    skill_name: str
    why_it_matters: str


class OpportunityInsights(Contract):
    facts: OpportunityFacts
    # Empty when the model could not write them.
    summary: str | None = None
    focus: list[FocusNote] = []


# --- Planning ----------------------------------------------------------------


class StudyStep(Contract):
    """One step of the plan that Growwise's planner already worked out."""

    skill_id: int
    skill_name: str
    importance: Literal["required", "preferred"]
    minutes: int
    starts_on: date
    ends_on: date
    fits: bool
    topics: list[str] = Field(min_length=1)
    about: str | None = None


class PlanFacts(Contract):
    deadline: date | None
    daily_minutes: int
    needed_minutes: int
    available_minutes: int | None
    steps: list[StudyStep]
    skills_to_assess: list[str]
    can_assess: bool
    uncovered_requirements: list[str]


class Activity(Contract):
    kind: Literal["read", "practise", "build", "explain"]
    topic: str
    text: str


class Task(Contract):
    """`assess` and `check` come from rules alone. `study` can have activities."""

    priority: int
    kind: Literal["assess", "study", "check"]
    title: str
    skill_id: int | None = None
    minutes: int | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    fits: bool | None = None
    reason: str
    advice: str | None = None
    activities: list[Activity] = []


class Plan(Contract):
    facts: PlanFacts
    tasks: list[Task]


# --- Learning ----------------------------------------------------------------


class Source(Contract):
    """A text from Growwise, shown to the student word for word."""

    title: str
    text: str


class TutorNote(Contract):
    """A question the student already answered, which helps with a new one."""

    title: str
    question: str
    answer: str
    # The explanation that Growwise showed with the answer.
    text: str


class Reference(Contract):
    """A part of Growwise's reference notes, with the page it is based on."""

    title: str
    text: str
    # A complete example. The tests run every one of them.
    code: str | None = None
    source_title: str
    source_url: str
    # "meaning" from the embedding model, "words" when it is not available.
    found_by: Literal["meaning", "words"]
    # How well it fits the question, from 0 to 1.
    score: float


class LearningTurn(Contract):
    question: str
    answer: str


class LearningRequest(Contract):
    skill: Skill
    job_title: str
    sources: list[Source] = Field(min_length=1)
    # Every question on the skill that the student has seen answered.
    notes: list[TutorNote] = []
    # The reference notes that fit the question, best first.
    references: list[Reference] = []
    # What the reference notes explain, if they cover the skill. The tutor then answers
    # from notes only. Empty for the other skills.
    reference_topics: list[str] = []
    # For a question that the rules cannot place: whether its meaning is close to this
    # skill. None when there is no embedding model to say so.
    is_close_to_skill: bool | None = None
    # None for the first explanation.
    question: str | None = None
    earlier: list[LearningTurn] = []


class Lesson(Contract):
    skill_id: int
    skill_name: str
    question: str | None
    sources: list[Source]
    # Written by the model. Never presented as Growwise material.
    explanation: str | None = None
    # "notes" when the explanation stays close to a Growwise note about the question,
    # "general" when it is the model's own knowledge, and "refused" when the question
    # is not about the skill. Without an explanation: "no_source" when the skill has
    # reference notes and none fits, and "withheld" when the model's text failed the
    # checks. None for lessons saved before this was recorded.
    basis: Literal["notes", "general", "refused", "no_source", "withheld"] | None = None
    # Why a text was withheld.
    problem: str | None = None
    # The reference notes about the question, with their sources.
    references: list[Reference] = []
    # What the student can ask instead, for "no_source".
    reference_topics: list[str] = []
    # The Growwise note about the question. Shown apart from what the model wrote, so
    # the student sees the checked text even when the model gets it wrong.
    note: TutorNote | None = None
    # Exact details of the explanation that no note confirms, such as a port.
    to_check: list[str] = []


# --- Interview ---------------------------------------------------------------


class InterviewRequest(Contract):
    job_title: str
    skill: Skill
    topic: str
    notes: list[Source]
    # So that the same question is not asked twice in one session.
    asked: list[str] = []
    # Questions asked in earlier runs for this student, regardless of answer state.
    previously_asked: list[str] = []
    # Answered in any run before. These can come again, but after new ones.
    practised: list[str] = []


class InterviewQuestion(Contract):
    skill_id: int
    skill_name: str
    topic: str
    question: str
    # Hidden from the student until they have answered.
    key_points: list[str] = Field(min_length=3, max_length=3)
    # Where the key points of a checked question can be read. None when AI wrote it.
    source: str | None = None
    is_repeated: bool = False
    repeat_reason: str | None = None


class AnswerToCheck(Contract):
    question_step_id: int
    question: InterviewQuestion
    answer: str


class CheckedPoint(Contract):
    text: str
    is_covered: bool


class RubricResult(Contract):
    criterion: str
    points: int = Field(ge=0)
    maximum: int = Field(ge=1)
    explanation: str
    # "ai" for a judgement of the model, "rule" for a plain count.
    judged_by: Literal["ai", "rule"]


class InterviewFeedback(Contract):
    """Practice only. It never becomes evidence of proficiency."""

    question_step_id: int
    points: list[CheckedPoint]
    rubric: list[RubricResult]
    strengths: list[str]
    missing_concepts: list[str]
    # Empty when the model could not write it.
    advice: str | None = None
