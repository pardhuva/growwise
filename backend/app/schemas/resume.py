from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints

from app.schemas.text import storable


class ResumeCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Several pages of text. Read once and never saved.
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000),
        BeforeValidator(storable),
    ]


class ResumeSkillResponse(BaseModel):
    skill_id: int
    skill_name: str
    in_resume: bool
    # None when the job does not ask for it.
    importance: Literal["required", "preferred"] | None
    # The job accepts another skill in its place.
    is_alternative: bool
    # What the student's own assessments show.
    status: Literal["met", "gap", "unverified"]


class ResumeCheckResponse(BaseModel):
    # What the job needs first, then what only the resume names.
    skills: list[ResumeSkillResponse]
    # Requirements without a Growwise skill, which the student compares themselves.
    uncovered_requirements: list[str]
