from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.opportunities import OpportunityId
from app.schemas.journey import (
    DashboardResponse,
    PreparationPlanResponse,
    StudyPlanTaskUpdateRequest,
    StudyPlanTaskUpdateResponse,
)
from app.services.journey_service import (
    StudyPlanTaskNotFoundError,
    get_dashboard,
    get_preparation_plan,
    set_study_plan_task_completion,
)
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


@router.put(
    "/opportunities/{opportunity_id}/plan/tasks/{task_key}",
    response_model=StudyPlanTaskUpdateResponse,
)
def update_preparation_plan_task(
    opportunity_id: OpportunityId,
    task_key: Annotated[str, Path(min_length=1, max_length=80)],
    payload: StudyPlanTaskUpdateRequest,
    today: Today,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark a study-plan task complete or incomplete without altering verified skill mastery."""
    try:
        return set_study_plan_task_completion(
            db,
            current_user.id,
            opportunity_id,
            task_key,
            payload.completed,
            today=today,
        )
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
    except StudyPlanTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
