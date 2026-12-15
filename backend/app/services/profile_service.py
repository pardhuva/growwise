from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.student_profile import StudentProfile
from app.schemas.profile import StudentProfileCreate, StudentProfileUpdate
from app.services.catalog_service import (
    InvalidCareerSelectionError,
    validate_field_and_path,
)


class ProfileAlreadyExistsError(Exception):
    """Raised when attempting to create a duplicate profile for a user."""


class ProfileNotFoundError(Exception):
    """Raised when a user's student profile does not exist."""


def get_profile_by_user_id(db: Session, user_id: int) -> StudentProfile | None:
    """Return the StudentProfile owned by `user_id`, or None if not created."""
    return (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == user_id)
        .first()
    )


def create_profile_for_user(
    db: Session,
    user_id: int,
    profile_data: StudentProfileCreate,
) -> StudentProfile:
    """Create a StudentProfile bound to `user_id`, rejecting duplicates."""
    existing = get_profile_by_user_id(db, user_id)
    if existing is not None:
        raise ProfileAlreadyExistsError("Student profile already exists.")

    validate_field_and_path(
        db,
        profile_data.career_field_id,
        profile_data.technology_path_id,
    )

    profile = StudentProfile(
        user_id=user_id,
        **profile_data.model_dump(),
    )

    try:
        db.add(profile)
        db.commit()
        db.refresh(profile)
    except IntegrityError as exc:
        db.rollback()
        raise ProfileAlreadyExistsError("Student profile already exists.") from exc

    return profile


def update_profile_for_user(
    db: Session,
    user_id: int,
    profile_data: StudentProfileUpdate,
) -> StudentProfile:
    """Update the existing StudentProfile owned by `user_id`."""
    profile = get_profile_by_user_id(db, user_id)
    if profile is None:
        raise ProfileNotFoundError("Student profile not found.")

    validate_field_and_path(
        db,
        profile_data.career_field_id,
        profile_data.technology_path_id,
    )

    for field, value in profile_data.model_dump().items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile
