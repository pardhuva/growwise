from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.opportunities import MAX_INTEGER, OpportunityId
from app.schemas.requirement import (
    GapReportResponse,
    RequirementResponse,
    RequirementWrite,
)
from app.services.opportunity_service import OpportunityNotFoundError
from app.services.requirement_service import (
    DuplicateRequirementError,
    InvalidRequirementError,
    RequirementNotFoundError,
    add_requirement,
    build_gap_report,
    delete_requirement,
    list_requirements,
    update_requirement,
)

router = APIRouter(
    prefix="/opportunities/{opportunity_id}",
    tags=["Opportunity Requirements"],
)

RequirementId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]

HTTP_STATUS_BY_ERROR = {
    OpportunityNotFoundError: status.HTTP_404_NOT_FOUND,
    RequirementNotFoundError: status.HTTP_404_NOT_FOUND,
    DuplicateRequirementError: status.HTTP_409_CONFLICT,
    InvalidRequirementError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}
REQUIREMENT_ERRORS = tuple(HTTP_STATUS_BY_ERROR)


def _raise_http(exc: Exception) -> NoReturn:
    raise HTTPException(
        status_code=HTTP_STATUS_BY_ERROR[type(exc)],
        # Other endpoints return these messages without the final full stop.
        detail=str(exc).removesuffix("."),
    )


@router.get("/requirements", response_model=list[RequirementResponse])
def get_requirements(
    opportunity_id: OpportunityId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List what the job asks for."""
    try:
        return list_requirements(db, current_user.id, opportunity_id)
    except REQUIREMENT_ERRORS as exc:
        _raise_http(exc)


@router.post(
    "/requirements",
    response_model=RequirementResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_requirement(
    opportunity_id: OpportunityId,
    payload: RequirementWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a requirement, matching catalog skills unless they are given."""
    try:
        return add_requirement(db, current_user.id, opportunity_id, payload)
    except REQUIREMENT_ERRORS as exc:
        _raise_http(exc)


@router.put("/requirements/{requirement_id}", response_model=RequirementResponse)
def replace_requirement(
    opportunity_id: OpportunityId,
    requirement_id: RequirementId,
    payload: RequirementWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Replace a requirement and its skill links."""
    try:
        return update_requirement(
            db, current_user.id, opportunity_id, requirement_id, payload
        )
    except REQUIREMENT_ERRORS as exc:
        _raise_http(exc)


@router.delete(
    "/requirements/{requirement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_requirement(
    opportunity_id: OpportunityId,
    requirement_id: RequirementId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a requirement."""
    try:
        delete_requirement(db, current_user.id, opportunity_id, requirement_id)
    except REQUIREMENT_ERRORS as exc:
        _raise_http(exc)


@router.get("/gap-report", response_model=GapReportResponse)
def get_gap_report(
    opportunity_id: OpportunityId,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare the job's requirements with the student's skill profile."""
    try:
        return build_gap_report(db, current_user.id, opportunity_id)
    except REQUIREMENT_ERRORS as exc:
        _raise_http(exc)
