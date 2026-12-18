from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    TypeAdapter,
    ValidationError,
)

from app.schemas.text import storable, storable_line

MAX_JOB_DESCRIPTION_LENGTH = 20_000
MAX_JOB_URL_LENGTH = 2048

_http_url = TypeAdapter(HttpUrl)


def _blank_to_none(value: Any) -> Any:
    return storable_line(value) or None if isinstance(value, str) else value


def _require_text(value: str) -> str:
    # Checked without trimming: the description is stored as the student gave it.
    if not value.strip():
        raise ValueError("Job description cannot be blank.")
    if not any(ch.isalpha() for ch in value):
        raise ValueError(
            "Job description must include readable words, not only numbers or symbols."
        )
    return value


def _web_link(value: str) -> str:
    """Accept only http(s) links; others, such as javascript:, could run code."""
    try:
        normalized = str(_http_url.validate_python(value))
    except ValidationError:
        raise ValueError(
            "Job URL must be a full link starting with http:// or https://."
        ) from None
    if len(normalized) > MAX_JOB_URL_LENGTH:
        raise ValueError(f"Job URL must be at most {MAX_JOB_URL_LENGTH} characters.")
    return normalized


ShortText = Annotated[
    str,
    BeforeValidator(storable_line),
    Field(min_length=1, max_length=200),
]


class OpportunityWrite(BaseModel):
    """Payload for creating an opportunity or replacing its editable fields."""

    title: ShortText
    company_name: ShortText
    job_description: Annotated[
        str,
        BeforeValidator(storable),
        Field(max_length=MAX_JOB_DESCRIPTION_LENGTH),
        AfterValidator(_require_text),
    ]
    application_deadline: Annotated[
        date | None, BeforeValidator(_blank_to_none)
    ] = None
    job_url: Annotated[
        Annotated[str, AfterValidator(_web_link)] | None,
        BeforeValidator(_blank_to_none),
    ] = None


ApplicationStatus = Literal[
    "interested",
    "preparing",
    "applied",
    "online_assessment",
    "interview",
    "selected",
    "rejected",
    "withdrawn",
]


class ApplicationStatusWrite(BaseModel):
    application_status: ApplicationStatus


class OpportunitySummaryResponse(BaseModel):
    """Opportunity as shown in a list, without its long description."""

    id: int
    title: str
    company_name: str
    application_deadline: date | None
    job_url: str | None
    application_status: ApplicationStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OpportunityDetailResponse(OpportunitySummaryResponse):
    job_description: str


class OpportunityListResponse(BaseModel):
    """One page of opportunities; `total` counts all of the student's."""

    items: list[OpportunitySummaryResponse]
    total: int
    limit: int
    offset: int
