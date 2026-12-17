from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.catalog import (
    CareerFieldResponse,
    SkillResponse,
    TechnologyPathResponse,
    TechnologyPathSkillsResponse,
)
from app.services.catalog_service import (
    CareerFieldNotFoundError,
    TechnologyPathNotFoundError,
    get_resolved_skills_for_path,
    list_career_fields,
    list_skills,
    list_technology_paths_for_field,
)

router = APIRouter(tags=["Career Catalog"])


@router.get("/career-fields", response_model=list[CareerFieldResponse])
def get_career_fields(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all active career fields."""
    return list_career_fields(db)


@router.get("/skills", response_model=list[SkillResponse])
def get_skills(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List every active catalog skill."""
    return list_skills(db)


@router.get(
    "/career-fields/{field_id}/technology-paths",
    response_model=list[TechnologyPathResponse],
)
def get_technology_paths(
    field_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List active technology paths belonging to a career field."""
    try:
        return list_technology_paths_for_field(db, field_id)
    except CareerFieldNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Career field not found",
        )


@router.get(
    "/technology-paths/{path_id}/skills",
    response_model=TechnologyPathSkillsResponse,
)
def get_path_skills(
    path_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return common field skills and path-specific skills with topics for a path."""
    try:
        field, path, common_skills, path_specific_skills = (
            get_resolved_skills_for_path(db, path_id)
        )
    except TechnologyPathNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Technology path not found",
        )

    return {
        "career_field": field,
        "technology_path": path,
        "common_skills": common_skills,
        "path_specific_skills": path_specific_skills,
    }
