from collections.abc import Callable
from typing import Annotated, NoReturn

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.core.rate_limit import suggestion_runs
from app.db.session import get_db, get_session_factory
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.opportunities import MAX_INTEGER, OpportunityId
from app.routers.requirements import HTTP_STATUS_BY_ERROR as REQUIREMENT_STATUSES
from app.schemas.requirement import RequirementResponse, RequirementWrite
from app.schemas.suggestion import SuggestionRunResponse, SuggestionsResponse
from app.services.llm_service import LLMService, build_local_llm_service
from app.services.suggestion_service import (
    SuggestionAlreadyAddedError,
    SuggestionNotFoundError,
    SuggestionRunInProgressError,
    SuggestionsDisabledError,
    accept_suggestion,
    dismiss_suggestion,
    get_suggestions,
    perform_run,
    start_run,
)

router = APIRouter(
    prefix="/opportunities/{opportunity_id}/suggestions",
    tags=["Requirement Suggestions"],
)

SuggestionId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]

HTTP_STATUS_BY_ERROR = {
    **REQUIREMENT_STATUSES,
    SuggestionsDisabledError: status.HTTP_403_FORBIDDEN,
    SuggestionNotFoundError: status.HTTP_404_NOT_FOUND,
    SuggestionRunInProgressError: status.HTTP_409_CONFLICT,
    SuggestionAlreadyAddedError: status.HTTP_409_CONFLICT,
}
SUGGESTION_ERRORS = tuple(HTTP_STATUS_BY_ERROR)


def _raise_http(exc: Exception) -> NoReturn:
    raise HTTPException(
        status_code=HTTP_STATUS_BY_ERROR[type(exc)],
        detail=str(exc).removesuffix("."),
    )


@router.get("", response_model=SuggestionsResponse)
def read_suggestions(
    opportunity_id: OpportunityId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Show the latest suggestions, or that the feature is switched off."""
    try:
        return get_suggestions(db, current_user.id, opportunity_id)
    except SUGGESTION_ERRORS as exc:
        _raise_http(exc)


@router.post(
    "",
    response_model=SuggestionRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def suggest_requirements(
    opportunity_id: OpportunityId,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    open_session: Callable[[], Session] = Depends(get_session_factory),
    llm: LLMService = Depends(build_local_llm_service),
):
    """Start looking for requirements. Only ever happens when asked."""
    try:
        run = start_run(db, current_user.id, opportunity_id, suggestion_runs.hit)
    except SUGGESTION_ERRORS as exc:
        _raise_http(exc)
    background_tasks.add_task(perform_run, run["id"], open_session, llm)
    return run


@router.post(
    "/{suggestion_id}/accept",
    response_model=RequirementResponse,
    status_code=status.HTTP_201_CREATED,
)
def accept(
    opportunity_id: OpportunityId,
    suggestion_id: SuggestionId,
    payload: RequirementWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a requirement, worded as the student confirmed it."""
    try:
        return accept_suggestion(
            db, current_user.id, opportunity_id, suggestion_id, payload
        )
    except SUGGESTION_ERRORS as exc:
        _raise_http(exc)


@router.post("/{suggestion_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss(
    opportunity_id: OpportunityId,
    suggestion_id: SuggestionId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Set a suggestion aside. It can still be added later."""
    try:
        dismiss_suggestion(db, current_user.id, opportunity_id, suggestion_id)
    except SUGGESTION_ERRORS as exc:
        _raise_http(exc)
