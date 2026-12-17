from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.opportunities import OpportunityId
from app.schemas.journey import DashboardResponse, PreparationPlanResponse
from app.services.journey_service import get_dashboard, get_preparation_plan
from app.services.opportunity_service import OpportunityNotFoundError

router = APIRouter(tags=["Preparation"])


def _student_today(
    today: Annotated[
        date | None,
        # Wide enough for any student, and far from the dates Python cannot hold.
        Query(ge=date(2000, 1, 1), le=date(2200, 1, 1)),
    ] = None,
) -> date:
    """The student's own calendar day, which can differ from the server's."""
    return today or datetime.now(timezone.utc).date()


Today = Annotated[date, Depends(_student_today)]


@router.get("/dashboard", response_model=DashboardResponse)
def read_dashboard(
    today: Today,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Summarize the student's jobs, skills and most useful next steps."""
    return get_dashboard(db, current_user.id, today)


@router.get(
    "/opportunities/{opportunity_id}/plan", response_model=PreparationPlanResponse
)
def read_preparation_plan(
    opportunity_id: OpportunityId,
    today: Today,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Plan the study of the job's proven gaps, up to its deadline."""
    try:
        return get_preparation_plan(db, current_user.id, opportunity_id, today)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
