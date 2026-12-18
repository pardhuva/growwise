"""Suggest requirements from a job description, for the student to confirm.

A suggestion is never a requirement. `accept_suggestion` is the only way from
one to the other, and only a student's own request reaches it.
"""

import logging
import re
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import app_settings
from app.models.opportunity import Opportunity
from app.models.requirement import OpportunityRequirement
from app.models.suggestion import RequirementSuggestion, SuggestionRun
from app.models.user import User
from app.schemas.requirement import RequirementWrite
from app.services.extraction import (
    PROMPT_VERSION,
    Label,
    Piece,
    apply_rules,
    label_with_rules_and_model,
    split_pieces,
)
from app.services.llm_service import LLMService
from app.services.ollama_client import (
    LLMConcurrencyError,
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from app.services.opportunity_service import get_opportunity_for_user
from app.services.requirement_items import is_choice, item_importance, split_items
from app.services.requirement_service import create_requirement, normalize_text
from app.services.skill_matching import find_skill_ids, read_skill_names

logger = logging.getLogger("growwise")

# Labels are measured as `PROMPT_VERSION`. Cutting them into items comes afterwards.
RUN_VERSION = f"{PROMPT_VERSION}+items-1"

LLM_ERRORS = (
    LLMConcurrencyError,
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
)


class SuggestionsDisabledError(Exception):
    """Raised when requirement suggestions are switched off."""


class SuggestionRunInProgressError(Exception):
    """Raised when the student already has a search running."""


class SuggestionNotFoundError(Exception):
    """Raised when a suggestion is missing from the student's opportunity."""


class SuggestionAlreadyAddedError(Exception):
    """Raised when a suggestion is already one of the job's requirements."""


def is_enabled() -> bool:
    return app_settings.REQUIREMENT_SUGGESTIONS != "off"


def _require_enabled() -> None:
    if not is_enabled():
        raise SuggestionsDisabledError("Requirement suggestions are switched off.")


def _serialize(run: SuggestionRun, current_text: str) -> dict:
    return {
        "id": run.id,
        "status": run.status,
        "method": run.method,
        "source_text": run.source_text,
        "is_outdated": run.source_text != current_text,
        "unchecked_lines": run.unchecked_lines,
        "created_at": run.created_at,
        "suggestions": run.suggestions,
    }


def get_suggestions(db: Session, user_id: int, opportunity_id: int) -> dict:
    """Return the latest run for the student's own opportunity."""
    opportunity = get_opportunity_for_user(db, user_id, opportunity_id)
    if not is_enabled():
        return {"is_enabled": False, "run": None}
    run = (
        db.query(SuggestionRun)
        .filter_by(opportunity_id=opportunity_id)
        .order_by(SuggestionRun.id.desc())
        .first()
    )
    return {
        "is_enabled": True,
        "run": run and _serialize(run, opportunity.job_description),
    }


def start_run(
    db: Session,
    user_id: int,
    opportunity_id: int,
    count_attempt: Callable[[str], None],
) -> dict:
    """Record a new run. `perform_run` then does the work.

    `count_attempt` refuses a student who started too many. It is called last, so
    a request refused for another reason does not use up an attempt.
    """
    _require_enabled()
    # Locking the student makes "one at a time" reliable across all their jobs.
    # This weaker lock does not block other requests that only refer to the
    # student, which could otherwise wait for each other forever.
    db.query(User.id).filter(User.id == user_id).with_for_update(key_share=True).one()
    opportunity = get_opportunity_for_user(
        db, user_id, opportunity_id, for_update=True
    )
    is_running = (
        db.query(SuggestionRun.id)
        .join(Opportunity, Opportunity.id == SuggestionRun.opportunity_id)
        .filter(Opportunity.user_id == user_id, SuggestionRun.status == "running")
        .first()
    )
    if is_running:
        raise SuggestionRunInProgressError(
            "A search is already running. Wait for it to finish."
        )
    count_attempt(str(user_id))
    run = SuggestionRun(
        opportunity_id=opportunity_id,
        status="running",
        method=app_settings.REQUIREMENT_SUGGESTIONS,
        version=RUN_VERSION,
        source_text=opportunity.job_description,
    )
    db.add(run)
    db.flush()
    started = _serialize(run, opportunity.job_description)
    db.commit()
    return started


def _find_labels(
    pieces: list[Piece], method: str, llm: LLMService
) -> tuple[list[tuple[Label, str]], int]:
    """Return each label with what found it, and how many lines nobody judged."""
    rules = apply_rules(pieces)
    labels, unchecked = rules.labels, len(rules.undecided)
    if method == "rules_and_ai" and rules.undecided:
        try:
            labels, _ = label_with_rules_and_model(pieces, llm)
            unchecked = 0
        except LLM_ERRORS:
            # The rules' suggestions are still useful. The student is told that
            # some lines were not checked.
            pass
    by_rule = {label.piece for label in rules.labels}
    return [
        (label, "rule" if label.piece in by_rule else "ai") for label in labels
    ], unchecked


def _already_added(db: Session, opportunity_id: int) -> set[str]:
    """Return texts the student already has, including those they reworded."""
    requirements = db.query(OpportunityRequirement).filter_by(
        opportunity_id=opportunity_id
    )
    accepted = (
        db.query(RequirementSuggestion)
        .join(RequirementSuggestion.run)
        .filter(
            SuggestionRun.opportunity_id == opportunity_id,
            RequirementSuggestion.requirement_id.is_not(None),
        )
    )
    return {normalize_text(item.text) for item in requirements} | {
        normalize_text(item.quote) for item in accepted
    }


def perform_run(
    run_id: int,
    open_session: Callable[[], Session],
    llm: LLMService,
) -> None:
    """Do a run's work in the background, and always record how it ended."""
    try:
        with open_session() as db:
            run = db.get(SuggestionRun, run_id)
            if run is None:
                return
            text, method = run.source_text, run.method
        # No database connection is held while the model works.
        pieces = split_pieces(text)
        labels, unchecked = _find_labels(pieces, method, llm)
        with open_session() as db:
            _finish(db, run_id, pieces, labels, unchecked)
    except Exception as exc:
        # The message could contain the student's text, so only its type is kept.
        logger.error(
            "A suggestion run failed",
            extra={"fields": {"run_id": run_id, "error": type(exc).__name__}},
        )
        with open_session() as db:
            db.query(SuggestionRun).filter_by(id=run_id, status="running").update(
                {"status": "failed", "finished_at": datetime.now(timezone.utc)}
            )
            db.commit()


def _finish(
    db: Session,
    run_id: int,
    pieces: list[Piece],
    labels: list[tuple[Label, str]],
    unchecked: int,
) -> None:
    # Locked so that the job cannot be deleted halfway through.
    opportunity = (
        db.query(Opportunity)
        .join(SuggestionRun, SuggestionRun.opportunity_id == Opportunity.id)
        .filter(SuggestionRun.id == run_id)
        .with_for_update(of=Opportunity)
        .first()
    )
    run = opportunity and db.get(SuggestionRun, run_id)
    if run is None or run.status != "running":
        return
    known = _already_added(db, opportunity.id)
    names = read_skill_names(db)
    # The skills suggested so far, with how much they matter.
    suggested: dict[int, str] = {}
    for label, found_by in labels:
        piece = pieces[label.piece]
        if normalize_text(piece.text) in known:
            continue
        # The same length as the source, so that positions stay right.
        text = re.sub(r"[\r\n]", " ", run.source_text[piece.start : piece.end])
        items = split_items(text, names) if label.kind == "skill" else [(0, len(text))]
        for start, end in items:
            importance = label.importance
            if len(items) > 1:
                importance = item_importance(text[start:end], importance)
            key = normalize_text(text[start:end])
            skills = find_skill_ids(text[start:end], names)
            is_repeated = len(items) > 1 and skills and all(
                suggested.get(skill) in (importance, "required") for skill in skills
            )
            if key in known or is_repeated:
                continue
            known.add(key)
            if label.kind == "skill":
                suggested |= {
                    skill: importance
                    for skill in skills
                    if suggested.get(skill) != "required"
                }
            run.suggestions.append(
                RequirementSuggestion(
                    source_start=piece.start + start,
                    source_end=piece.start + end,
                    kind=label.kind,
                    importance=importance,
                    found_by=found_by,
                )
            )
    run.unchecked_lines = unchecked
    run.status = "completed"
    run.finished_at = datetime.now(timezone.utc)
    db.commit()


def fail_interrupted_runs(db: Session) -> None:
    """Close runs that a restart cut off, so the student can try again.

    Correct for one backend process, which is how Growwise runs.
    """
    db.query(SuggestionRun).filter_by(status="running").update(
        {"status": "failed", "finished_at": datetime.now(timezone.utc)}
    )
    db.commit()


def _find_suggestion(
    db: Session, opportunity_id: int, suggestion_id: int
) -> RequirementSuggestion:
    suggestion = (
        db.query(RequirementSuggestion)
        .join(RequirementSuggestion.run)
        .filter(
            RequirementSuggestion.id == suggestion_id,
            SuggestionRun.opportunity_id == opportunity_id,
        )
        .first()
    )
    if suggestion is None:
        raise SuggestionNotFoundError("Suggestion not found.")
    if suggestion.requirement_id is not None:
        raise SuggestionAlreadyAddedError("You already added this suggestion.")
    return suggestion


def _decide(suggestion: RequirementSuggestion, decision: str) -> None:
    suggestion.decision = decision
    suggestion.decided_at = datetime.now(timezone.utc)


def accept_suggestion(
    db: Session,
    user_id: int,
    opportunity_id: int,
    suggestion_id: int,
    data: RequirementWrite,
) -> dict:
    """Save what the student confirmed, which may differ from the suggestion.

    The suggestion's kind and importance are kept unless the student sent others.
    Otherwise the defaults would make every preferred skill a required one.
    """
    _require_enabled()
    # The lock makes sure two clicks cannot add the same suggestion twice.
    get_opportunity_for_user(db, user_id, opportunity_id, for_update=True)
    suggestion = _find_suggestion(db, opportunity_id, suggestion_id)
    kept = {
        name: getattr(suggestion, name)
        for name in ("kind", "importance")
        if name not in data.model_fields_set
    }
    if "skill_match" not in data.model_fields_set:
        is_enough = is_choice(data.text, read_skill_names(db))
        kept["skill_match"] = "any" if is_enough else "all"
    requirement = create_requirement(
        db, user_id, opportunity_id, data.model_copy(update=kept)
    )
    suggestion.requirement_id = requirement["id"]
    _decide(suggestion, "added")
    db.commit()
    return requirement


def dismiss_suggestion(
    db: Session, user_id: int, opportunity_id: int, suggestion_id: int
) -> None:
    """Remember that the student does not want this suggestion."""
    _require_enabled()
    get_opportunity_for_user(db, user_id, opportunity_id, for_update=True)
    _decide(_find_suggestion(db, opportunity_id, suggestion_id), "dismissed")
    db.commit()
