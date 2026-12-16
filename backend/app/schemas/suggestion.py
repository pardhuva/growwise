from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class SuggestionResponse(BaseModel):
    """An unconfirmed suggestion, with its place in the job description."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    # Copied exactly from `source_text[source_start:source_end]`.
    quote: str
    source_start: int
    source_end: int
    kind: str
    importance: str
    found_by: Literal["rule", "ai"]
    decision: Literal["pending", "added", "dismissed"]
    requirement_id: int | None


class SuggestionRunResponse(BaseModel):
    id: int
    status: Literal["running", "completed", "failed"]
    method: Literal["rules", "rules_and_ai"]
    source_text: str
    # True when the job description was edited after this run.
    is_outdated: bool
    unchecked_lines: int | None
    created_at: datetime
    suggestions: list[SuggestionResponse]


class SuggestionsResponse(BaseModel):
    """The latest run, or None. Nothing runs when suggestions are switched off."""

    is_enabled: bool
    run: SuggestionRunResponse | None
