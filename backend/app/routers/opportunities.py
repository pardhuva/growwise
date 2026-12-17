from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.opportunity import (
    ApplicationStatusWrite,
    OpportunityDetailResponse,
    OpportunityListResponse,
    OpportunityWrite,
)
from app.services.opportunity_service import (
    OpportunityNotFoundError,
    create_opportunity_for_user,
    delete_opportunity_for_user,
    get_opportunity_for_user,
    list_opportunities_for_user,
    set_application_status,
    update_opportunity_for_user,
)

router = APIRouter(prefix="/opportunities", tags=["Opportunities"])

# Larger numbers do not fit PostgreSQL's integer type and would cause a 500.
MAX_INTEGER = 2**31 - 1

OpportunityId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]


def _not_found() -> HTTPException:
    # Same answer for missing and not owned, so ids cannot be probed.
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Opportunity not found",
    )


@router.post(
    "",
    response_model=OpportunityDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_opportunity(
    payload: OpportunityWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a job the authenticated student wants to prepare for."""
    return create_opportunity_for_user(db, current_user.id, payload)


@router.get("", response_model=OpportunityListResponse)
def list_my_opportunities(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=MAX_INTEGER)] = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List the student's opportunities, newest first."""
    items, total = list_opportunities_for_user(
        db, current_user.id, limit=limit, offset=offset
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/{opportunity_id}", response_model=OpportunityDetailResponse)
def get_opportunity(
    opportunity_id: OpportunityId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve one of the student's opportunities."""
    try:
        return get_opportunity_for_user(db, current_user.id, opportunity_id)
    except OpportunityNotFoundError:
        raise _not_found()


@router.put("/{opportunity_id}", response_model=OpportunityDetailResponse)
def update_opportunity(
    opportunity_id: OpportunityId,
    payload: OpportunityWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Replace the editable fields; omitted optional fields are cleared."""
    try:
        return update_opportunity_for_user(
            db, current_user.id, opportunity_id, payload
        )
    except OpportunityNotFoundError:
        raise _not_found()


@router.put(
    "/{opportunity_id}/application-status", status_code=status.HTTP_204_NO_CONTENT
)
def update_application_status(
    opportunity_id: OpportunityId,
    payload: ApplicationStatusWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Record how far the application has come. Readiness is not affected."""
    try:
        set_application_status(
            db, current_user.id, opportunity_id, payload.application_status
        )
    except OpportunityNotFoundError:
        raise _not_found()


@router.delete("/{opportunity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_opportunity(
    opportunity_id: OpportunityId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete one of the student's opportunities."""
    try:
        delete_opportunity_for_user(db, current_user.id, opportunity_id)
    except OpportunityNotFoundError:
        raise _not_found()
