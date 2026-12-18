from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
)

from app.schemas.text import storable
from app.services.agents.contracts import (
    Contract,
    InterviewFeedback,
    Lesson,
    OpportunityInsights,
    Plan,
)

MAX_ID = 2_147_483_647
SkillId = Annotated[int, Field(ge=1, le=MAX_ID)]


class ExplanationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: SkillId
    # Left out to get a first explanation of the skill.
    question: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, min_length=3, max_length=500),
            BeforeValidator(storable),
        ]
        | None
    ) = None


class NextQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: SkillId


class InterviewAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_step_id: Annotated[int, Field(ge=1, le=MAX_ID)]
    answer: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=3000),
        BeforeValidator(storable),
    ]


class AskedQuestion(Contract):
    """An interview question, without the key points that would answer it."""

    skill_id: int
    skill_name: str
    topic: str
    question: str
    # Where the key points can be read. None when AI wrote the question.
    source: str | None = None
    is_repeated: bool = False
    repeat_reason: str | None = None


class AgentStepResponse(BaseModel):
    id: int
    agent: Literal["opportunity", "planning", "learning", "interview"]
    action: Literal["analyse", "plan", "explain", "ask", "evaluate"]
    status: Literal["pending", "running", "completed", "partial", "failed", "skipped"]
    error: (
        Literal[
            "timeout", "unavailable", "busy", "invalid_output", "interrupted", "error"
        ]
        | None
    )
    # The model that wrote text here. None means that only rules were used.
    model: str | None
    input: dict | None
    output: (
        OpportunityInsights | Plan | Lesson | AskedQuestion | InterviewFeedback | None
    )
    started_at: datetime | None
    finished_at: datetime | None


class AgentRunResponse(BaseModel):
    id: int
    status: Literal["running", "completed", "partial", "failed"]
    created_at: datetime
    finished_at: datetime | None
    # The four agents in order, then whatever the student asked for afterwards.
    steps: list[AgentStepResponse]


class AgentWorkspaceResponse(BaseModel):
    run: AgentRunResponse | None
    # The requirements or the student's skills changed since the run.
    is_outdated: bool
