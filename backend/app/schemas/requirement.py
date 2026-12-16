import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, Field
from pydantic_core import PydanticCustomError

from app.schemas.text import storable_line

RequirementStatus = Literal["met", "gap", "unverified", "unmapped"]
SkillId = Annotated[int, Field(ge=1, le=2**31 - 1)]

# Words that say how much something matters, or only lead up to it. Text made of
# nothing else, such as "must." or "is a plus", names no requirement.
_EMPTY_WORDS = frozenset(
    "must should required require requires requirement requirements mandatory "
    "compulsory essential necessary needed need needs expected preferred preferable "
    "preferably desired desirable optional plus advantage bonus nice good great big "
    "huge strong strongly highly added "
    "skill skills knowledge experience understanding familiarity candidate candidates "
    "a an the and or of in on to for with as is are be will would have has you your we our"
    .split()
)


def names_something(text: str) -> bool:
    """Say whether text names anything a job could ask for.

    It looks at the words, not the length: "C" and "Git" are complete.
    """
    words = re.findall(r"[^\W_]+", text.lower())
    return any(word not in _EMPTY_WORDS for word in words)


def _must_name_something(text: str) -> str:
    if not names_something(text):
        raise PydanticCustomError(
            "names_nothing",
            "Say what the job asks for. Words such as 'must' or 'a plus' are not "
            "enough on their own.",
        )
    return text


class RequirementWrite(BaseModel):
    """Payload for adding a requirement or replacing one."""

    kind: Literal["skill", "responsibility", "qualification"] = "skill"
    importance: Literal["required", "preferred"] = "required"
    text: Annotated[
        str,
        BeforeValidator(storable_line),
        Field(min_length=1, max_length=300),
        AfterValidator(_must_name_something),
    ]
    skill_match: Literal["all", "any"] = "all"
    # None asks the server to match skills from the text. A list, even an empty
    # one, is the student's own choice and is stored as given.
    skill_ids: list[SkillId] | None = Field(default=None, max_length=10)


class RequirementSkillResponse(BaseModel):
    skill_id: int
    skill_name: str
    origin: str


class RequirementResponse(BaseModel):
    id: int
    kind: str
    importance: str
    text: str
    skill_match: str
    skills: list[RequirementSkillResponse]


class GapReportSkillResponse(BaseModel):
    """A mapped skill as the global profile currently describes it."""

    skill_id: int
    skill_name: str
    status: RequirementStatus
    proficiency_band: str
    proficiency_score: float | None
    is_provisional: bool
    confidence_level: str
    freshness_status: str


class GapReportItemResponse(BaseModel):
    requirement_id: int
    kind: str
    importance: str
    text: str
    skill_match: str
    status: RequirementStatus
    # False for qualifications such as degrees, which Growwise cannot assess.
    counts_towards_readiness: bool
    skills: list[GapReportSkillResponse]


class GapReportCounts(BaseModel):
    met: int
    gap: int
    unverified: int
    unmapped: int


class GapReportResponse(BaseModel):
    opportunity_id: int
    # Share of the job's requirements with enough evidence to judge.
    coverage_percentage: float | None
    # Share of those that are met. None until coverage is high enough.
    readiness_percentage: float | None
    minimum_coverage_for_readiness: float
    required: GapReportCounts
    preferred: GapReportCounts
    items: list[GapReportItemResponse]
