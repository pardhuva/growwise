"""Shared clean-up for text typed or pasted by students."""

import re
from typing import Any


def storable(value: Any) -> Any:
    """Drop characters PostgreSQL text cannot hold, so saving never crashes."""
    if not isinstance(value, str):
        return value
    without_nulls = value.replace("\x00", "")
    return without_nulls.encode("utf-8", "replace").decode("utf-8")


def storable_line(value: Any) -> Any:
    """Clean and trim a short, single-line value."""
    value = storable(value)
    return value.strip() if isinstance(value, str) else value


def without_line_breaks(text: str) -> str:
    """Put a sentence that was wrapped over several lines on one line."""
    return re.sub(r"\s*[\r\n]\s*", " ", text)
