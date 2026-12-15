from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.intelligence import (
    ProgressHistoryOverviewResponse,
    RevisionRecommendationResponse,
    SkillIntelligenceDetailResponse,
    SkillIntelligenceOverviewResponse,
)
from app.services.intelligence_service import (
    SkillNotFoundError,
    get_revision_recommendations,
    get_student_progress_history,
    get_student_skill_detail,
    get_student_skills_intelligence,
)

router = APIRouter(prefix="/intelligence", tags=["Student Intelligence"])


@router.get("/skills", response_model=SkillIntelligenceOverviewResponse)
def read_student_skill_intelligence(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated student's skill-level intelligence profile."""
    return get_student_skills_intelligence(db, current_user.id)


@router.get(
    "/skills/{skill_id}",
    response_model=SkillIntelligenceDetailResponse,
)
def read_student_skill_detail(
    skill_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve topic-level evidence and history for one skill."""
    try:
        return get_student_skill_detail(db, current_user.id, skill_id)
    except SkillNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )


@router.get("/progress", response_model=ProgressHistoryOverviewResponse)
def read_student_progress_history(
    skill_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated student's skill progress history."""
    try:
        return get_student_progress_history(db, current_user.id, skill_id=skill_id)
    except SkillNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )


@router.get(
    "/revision-recommendations",
    response_model=list[RevisionRecommendationResponse],
)
def read_revision_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve prioritized revision recommendations for the authenticated student."""
    return get_revision_recommendations(db, current_user.id)
