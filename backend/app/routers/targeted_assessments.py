from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.opportunities import OpportunityId
from app.schemas.assessment import (
    AssessmentDetailResponse,
    TargetedAssessmentRequest,
    TargetedPreviewResponse,
)
from app.schemas.requirement import SkillId
from app.services.assessment_service import (
    AssessmentInProgressError,
    NoQuestionsAvailableError,
    serialize_assessment_detail,
)
from app.services.opportunity_service import OpportunityNotFoundError
from app.services.targeted_assessment_service import (
    InvalidTargetError,
    create_targeted_assessment,
    plan_targeted_assessment,
)

router = APIRouter(
    prefix="/opportunities/{opportunity_id}/assessments",
    tags=["Targeted Assessments"],
)


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Opportunity not found",
    )


@router.get("/preview", response_model=TargetedPreviewResponse)
def preview_targeted_assessment(
    opportunity_id: OpportunityId,
    skill_ids: Annotated[list[SkillId] | None, Query(max_length=50)] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explain which of the job's skills would be assessed, and why."""
    try:
        plan = plan_targeted_assessment(
            db, current_user.id, opportunity_id, skill_ids
        )
    except OpportunityNotFoundError:
        raise _not_found()
    except InvalidTargetError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    return {
        "total_questions": sum(item.planned_questions for item in plan.skills),
        "skills": plan.skills,
    }


@router.post(
    "",
    response_model=AssessmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_targeted_assessment(
    opportunity_id: OpportunityId,
    payload: TargetedAssessmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start an assessment of the skills this job asks for."""
    try:
        assessment = create_targeted_assessment(
            db,
            current_user.id,
            opportunity_id,
            skill_ids=payload.skill_ids,
            experience_level=payload.experience_level,
            force_new=payload.force_new,
        )
    except OpportunityNotFoundError:
        raise _not_found()
    except InvalidTargetError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    except AssessmentInProgressError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except NoQuestionsAvailableError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return serialize_assessment_detail(db, assessment)
