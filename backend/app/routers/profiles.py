from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.profile import (
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.services.catalog_service import InvalidCareerSelectionError
from app.services.profile_service import (
    ProfileAlreadyExistsError,
    ProfileNotFoundError,
    create_profile_for_user,
    get_profile_by_user_id,
    update_profile_for_user,
)

router = APIRouter(prefix="/profiles", tags=["Student Profiles"])


@router.post(
    "/me",
    response_model=StudentProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_my_profile(
    profile_data: StudentProfileCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create the authenticated user's student profile."""
    try:
        return create_profile_for_user(db, current_user.id, profile_data)
    except InvalidCareerSelectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )
    except ProfileAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student profile already exists",
        )


@router.get("/me", response_model=StudentProfileResponse | None)
def get_my_profile(
    allow_missing: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated user's student profile."""
    profile = get_profile_by_user_id(db, current_user.id)
    if profile is None:
        if allow_missing:
            return None
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )
    return profile


@router.put("/me", response_model=StudentProfileResponse)
def update_my_profile(
    profile_data: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the authenticated user's student profile."""
    try:
        return update_profile_for_user(db, current_user.id, profile_data)
    except InvalidCareerSelectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        )
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )
