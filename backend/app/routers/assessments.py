from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.assessment import (
    AssessmentCreateRequest,
    AssessmentDetailResponse,
    AssessmentPreviewResponse,
    AssessmentResultResponse,
    AssessmentSelectionRequest,
    AssessmentSubmitRequest,
    AssessmentSummaryResponse,
    DraftAnswersRequest,
)
from app.services.assessment_service import (
    AssessmentAlreadySubmittedError,
    AssessmentInProgressError,
    AssessmentNotFoundError,
    InvalidAnswerPayloadError,
    NoQuestionsAvailableError,
    create_assessment_for_user,
    get_assessment_results_data,
    get_user_assessment_detail,
    list_user_assessments,
    preview_assessment_for_user,
    save_draft_answers,
    serialize_assessment_detail,
    serialize_assessment_summary,
    submit_assessment_answers,
)
from app.services.catalog_service import InvalidCareerSelectionError

router = APIRouter(prefix="/assessments", tags=["Assessments"])


@router.post(
    "",
    response_model=AssessmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_assessment(
    payload: AssessmentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new assessment session for the authenticated student."""
    try:
        assessment = create_assessment_for_user(db, current_user.id, payload)
    except InvalidCareerSelectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )
    except AssessmentInProgressError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except NoQuestionsAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    return serialize_assessment_detail(db, assessment)


@router.get("", response_model=list[AssessmentSummaryResponse])
def get_my_assessments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all assessments created by the authenticated student."""
    assessments = list_user_assessments(db, current_user.id)
    return [serialize_assessment_summary(item) for item in assessments]


# Declared before "/{assessment_id}", which would otherwise match "preview".
@router.get("/preview", response_model=AssessmentPreviewResponse)
def preview_assessment(
    selection: Annotated[AssessmentSelectionRequest, Query()],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Report how many questions would be repeats, without starting anything."""
    try:
        return preview_assessment_for_user(db, current_user.id, selection)
    except InvalidCareerSelectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )
    except NoQuestionsAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )


@router.get("/{assessment_id}", response_model=AssessmentDetailResponse)
def get_assessment(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a student's assessment and questions without answer keys."""
    try:
        assessment = get_user_assessment_detail(db, current_user.id, assessment_id)
    except AssessmentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )
    return serialize_assessment_detail(db, assessment)


@router.put("/{assessment_id}/draft-answers", status_code=status.HTTP_204_NO_CONTENT)
def save_answers_so_far(
    assessment_id: int,
    payload: DraftAnswersRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Keep answers to an unfinished assessment, without grading them."""
    try:
        save_draft_answers(db, current_user.id, assessment_id, payload)
    except AssessmentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )
    except AssessmentAlreadySubmittedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except InvalidAnswerPayloadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )


@router.post("/{assessment_id}/submit", response_model=AssessmentResultResponse)
def submit_assessment(
    assessment_id: int,
    payload: AssessmentSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit assessment answers, evaluate deterministically, and return results."""
    try:
        submit_assessment_answers(db, current_user.id, assessment_id, payload)
        return get_assessment_results_data(db, current_user.id, assessment_id)
    except AssessmentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )
    except AssessmentAlreadySubmittedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except InvalidAnswerPayloadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )


@router.get("/{assessment_id}/results", response_model=AssessmentResultResponse)
def get_assessment_results(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve deterministic evaluation results and skill gap report."""
    try:
        return get_assessment_results_data(db, current_user.id, assessment_id)
    except AssessmentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )
    except AssessmentAlreadySubmittedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
