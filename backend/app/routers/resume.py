from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.opportunities import OpportunityId
from app.schemas.resume import ResumeCheckRequest, ResumeCheckResponse
from app.services.opportunity_service import OpportunityNotFoundError
from app.services.resume_service import check_resume

router = APIRouter(tags=["Preparation"])


@router.post(
    "/opportunities/{opportunity_id}/resume-check", response_model=ResumeCheckResponse
)
def check_my_resume(
    opportunity_id: OpportunityId,
    payload: ResumeCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare resume text with the job's skills. The text is not saved."""
    try:
        return check_resume(db, current_user.id, opportunity_id, payload.text)
    except OpportunityNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opportunity not found",
        )
