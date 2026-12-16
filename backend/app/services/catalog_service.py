from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import (
    CareerField,
    CareerFieldSkill,
    Skill,
    TechnologyPath,
    TechnologyPathSkill,
)


class CareerFieldNotFoundError(Exception):
    """Raised when a career field does not exist or is inactive."""


class TechnologyPathNotFoundError(Exception):
    """Raised when a technology path does not exist or is inactive."""


class InvalidCareerSelectionError(Exception):
    """Raised when career_field_id and technology_path_id are incompatible."""


def list_career_fields(db: Session) -> list[CareerField]:
    """Return all active career fields ordered by name."""
    return (
        db.query(CareerField)
        .filter(CareerField.is_active.is_(True))
        .order_by(CareerField.id)
        .all()
    )


def list_skills(db: Session) -> list[Skill]:
    """Return all active skills by name, for linking to job requirements."""
    return (
        db.query(Skill)
        .filter(Skill.is_active.is_(True))
        .order_by(func.lower(Skill.name))
        .all()
    )


def list_technology_paths_for_field(
    db: Session,
    career_field_id: int,
) -> list[TechnologyPath]:
    """Return active technology paths for a career field."""
    field = (
        db.query(CareerField)
        .filter(
            CareerField.id == career_field_id,
            CareerField.is_active.is_(True),
        )
        .first()
    )
    if field is None:
        raise CareerFieldNotFoundError("Career field not found.")

    return (
        db.query(TechnologyPath)
        .filter(
            TechnologyPath.career_field_id == career_field_id,
            TechnologyPath.is_active.is_(True),
        )
        .order_by(TechnologyPath.id)
        .all()
    )


def get_resolved_skills_for_path(
    db: Session,
    technology_path_id: int,
) -> tuple[CareerField, TechnologyPath, list[dict], list[dict]]:
    """Resolve common field skills and path-specific skills with topics for a path."""
    path = (
        db.query(TechnologyPath)
        .options(selectinload(TechnologyPath.career_field))
        .filter(
            TechnologyPath.id == technology_path_id,
            TechnologyPath.is_active.is_(True),
        )
        .first()
    )
    if path is None or not path.career_field.is_active:
        raise TechnologyPathNotFoundError("Technology path not found.")

    field = path.career_field

    field_links = (
        db.query(CareerFieldSkill)
        .options(selectinload(CareerFieldSkill.skill).selectinload(Skill.topics))
        .filter(CareerFieldSkill.career_field_id == field.id)
        .order_by(CareerFieldSkill.display_order, CareerFieldSkill.id)
        .all()
    )

    path_links = (
        db.query(TechnologyPathSkill)
        .options(selectinload(TechnologyPathSkill.skill).selectinload(Skill.topics))
        .filter(TechnologyPathSkill.technology_path_id == path.id)
        .order_by(TechnologyPathSkill.display_order, TechnologyPathSkill.id)
        .all()
    )

    seen_skill_ids: set[int] = set()
    common_skills: list[dict] = []
    for link in field_links:
        skill = link.skill
        if not skill.is_active or skill.id in seen_skill_ids:
            continue
        seen_skill_ids.add(skill.id)
        common_skills.append(
            {
                "id": skill.id,
                "slug": skill.slug,
                "name": skill.name,
                "description": skill.description,
                "skill_scope": "common",
                "topics": sorted(skill.topics, key=lambda t: (t.display_order, t.id)),
            }
        )

    path_specific_skills: list[dict] = []
    for link in path_links:
        skill = link.skill
        if not skill.is_active or skill.id in seen_skill_ids:
            continue
        seen_skill_ids.add(skill.id)
        path_specific_skills.append(
            {
                "id": skill.id,
                "slug": skill.slug,
                "name": skill.name,
                "description": skill.description,
                "skill_scope": "path_specific",
                "topics": sorted(skill.topics, key=lambda t: (t.display_order, t.id)),
            }
        )

    return field, path, common_skills, path_specific_skills


def validate_field_and_path(
    db: Session,
    career_field_id: int | None,
    technology_path_id: int | None,
) -> tuple[CareerField | None, TechnologyPath | None]:
    """Ensure career_field_id and technology_path_id exist, are active, and match."""
    field: CareerField | None = None
    path: TechnologyPath | None = None

    if technology_path_id is not None and career_field_id is None:
        raise InvalidCareerSelectionError(
            "career_field_id is required when technology_path_id is provided."
        )

    if career_field_id is not None:
        field = (
            db.query(CareerField)
            .filter(
                CareerField.id == career_field_id,
                CareerField.is_active.is_(True),
            )
            .first()
        )
        if field is None:
            raise InvalidCareerSelectionError("Selected career field was not found.")

    if technology_path_id is not None:
        path = (
            db.query(TechnologyPath)
            .filter(
                TechnologyPath.id == technology_path_id,
                TechnologyPath.is_active.is_(True),
            )
            .first()
        )
        if path is None:
            raise InvalidCareerSelectionError("Selected technology path was not found.")
        if path.career_field_id != career_field_id:
            raise InvalidCareerSelectionError(
                "Selected technology path does not belong to the selected career field."
            )

    return field, path
