"""Save a record of each language model call."""

import logging

from app.db.session import SessionLocal
from app.models.llm_call import LLMCall

logger = logging.getLogger("growwise")


def save_llm_call(call: LLMCall) -> None:
    """Save in a separate transaction, so a failed request is still recorded.

    A problem with the log must never break the feature being logged.
    """
    try:
        with SessionLocal() as db:
            db.add(call)
            db.commit()
    except Exception:
        logger.exception("Could not save an LLM call record")
