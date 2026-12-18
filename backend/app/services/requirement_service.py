from datetime import datetime

from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Skill
from app.models.requirement import OpportunityRequirement, RequirementSkill
from app.schemas.requirement import RequirementWrite
from app.services.intelligence_service import get_skill_snapshots
from app.services.opportunity_service import get_opportunity_for_user
from app.services.readiness import (
    GAP,
    MET,
    MIN_COVERAGE_FOR_READINESS,
    UNMAPPED,
    UNVERIFIED,
    Requirement,
    compute_readiness,
    count_separately,
    requirement_status,
    skill_status,
)
from app.services.skill_matching import match_skills

MAX_REQUIREMENTS = 100


class RequirementNotFoundError(Exception):
    """Raised when a requirement is missing from the student's opportunity."""


class InvalidRequirementError(Exception):
    """Raised when a requirement cannot be saved as given."""


class DuplicateRequirementError(Exception):
    """Raised when the opportunity already has this requirement."""


def _load_requirements(
    db: Session,
    opportunity_id: int,
) -> list[OpportunityRequirement]:
    return (
        db.query(OpportunityRequirement)
        .options(
            selectinload(OpportunityRequirement.skill_links).selectinload(
                RequirementSkill.skill
            )
        )
        .filter(OpportunityRequirement.opportunity_id == opportunity_id)
        .order_by(OpportunityRequirement.id)
        .all()
    )


def _serialize(requirement: OpportunityRequirement) -> dict:
    return {
        "id": requirement.id,
        "kind": requirement.kind,
        "importance": requirement.importance,
        "text": requirement.text,
        "skill_match": requirement.skill_match,
        "skills": [
            {
                "skill_id": link.skill_id,
                "skill_name": link.skill.name,
                "origin": link.origin,
            }
            for link in requirement.skill_links
        ],
    }


def _resolve_skills(db: Session, data: RequirementWrite) -> tuple[list[int], str]:
    """Return the skill ids to link and who chose them."""
    if data.skill_ids is None:
        # A degree or years of experience is not something a skill can prove.
        if data.kind == "qualification":
            return [], "alias"
        return match_skills(db, data.text), "alias"

    skill_ids = list(dict.fromkeys(data.skill_ids))
    if skill_ids and data.kind == "qualification":
        raise InvalidRequirementError("Qualifications cannot be linked to skills.")
    known = db.query(Skill.id).filter(
        Skill.id.in_(skill_ids), Skill.is_active.is_(True)
    )
    if known.count() != len(skill_ids):
        raise InvalidRequirementError("One of the selected skills does not exist.")
    return skill_ids, "student"


def _apply(
    db: Session,
    requirement: OpportunityRequirement,
    data: RequirementWrite,
) -> None:
    skill_ids, origin = _resolve_skills(db, data)
    requirement.kind = data.kind
    requirement.importance = data.importance
    requirement.text = data.text
    requirement.skill_match = data.skill_match
    # Reuse links that stay: the database allows each skill only once, and new
    # rows are written before old ones are removed.
    current = {link.skill_id: link for link in requirement.skill_links}
    if data.kind == "responsibility" and current.keys() == set(skill_ids):
        # Saving the form again is not a decision about the skills it showed.
        origin = next((link.origin for link in current.values()), origin)
    links = []
    for skill_id in skill_ids:
        link = current.get(skill_id) or RequirementSkill(skill_id=skill_id)
        link.origin = origin
        links.append(link)
    requirement.skill_links = links


def normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def _reject_duplicate(
    existing: list[OpportunityRequirement],
    text: str,
    ignore_id: int | None = None,
) -> None:
    """A repeated requirement would count twice towards readiness."""
    if any(
        item.id != ignore_id and normalize_text(item.text) == normalize_text(text)
        for item in existing
    ):
        raise DuplicateRequirementError("This opportunity already has that requirement.")


def _find(
    requirements: list[OpportunityRequirement],
    requirement_id: int,
) -> OpportunityRequirement:
    for item in requirements:
        if item.id == requirement_id:
            return item
    raise RequirementNotFoundError("Requirement not found.")


def list_requirements(db: Session, user_id: int, opportunity_id: int) -> list[dict]:
    """Return the opportunity's requirements in the order they were added."""
    get_opportunity_for_user(db, user_id, opportunity_id)
    return [_serialize(item) for item in _load_requirements(db, opportunity_id)]


def create_requirement(
    db: Session,
    user_id: int,
    opportunity_id: int,
    data: RequirementWrite,
) -> dict:
    """Check and write a new requirement. The caller commits."""
    # Locking the opportunity makes the limit and duplicate checks reliable.
    get_opportunity_for_user(db, user_id, opportunity_id, for_update=True)
    existing = _load_requirements(db, opportunity_id)
    if len(existing) >= MAX_REQUIREMENTS:
        raise InvalidRequirementError(
            f"An opportunity can have at most {MAX_REQUIREMENTS} requirements."
        )
    _reject_duplicate(existing, data.text)

    requirement = OpportunityRequirement(opportunity_id=opportunity_id)
    _apply(db, requirement, data)
    db.add(requirement)
    db.flush()
    return _serialize(requirement)


def add_requirement(
    db: Session,
    user_id: int,
    opportunity_id: int,
    data: RequirementWrite,
) -> dict:
    """Add a requirement to the student's own opportunity."""
    saved = create_requirement(db, user_id, opportunity_id, data)
    db.commit()
    return saved


def update_requirement(
    db: Session,
    user_id: int,
    opportunity_id: int,
    requirement_id: int,
    data: RequirementWrite,
) -> dict:
    """Replace a requirement and its skill links."""
    get_opportunity_for_user(db, user_id, opportunity_id, for_update=True)
    existing = _load_requirements(db, opportunity_id)
    requirement = _find(existing, requirement_id)
    _reject_duplicate(existing, data.text, ignore_id=requirement_id)

    _apply(db, requirement, data)
    db.flush()
    # Read before the commit, which releases the lock.
    saved = _serialize(requirement)
    db.commit()
    return saved


def delete_requirement(
    db: Session,
    user_id: int,
    opportunity_id: int,
    requirement_id: int,
) -> None:
    """Remove a requirement. Skills and evidence are not affected."""
    get_opportunity_for_user(db, user_id, opportunity_id, for_update=True)
    db.delete(_find(_load_requirements(db, opportunity_id), requirement_id))
    db.commit()


def build_gap_report(
    db: Session,
    user_id: int,
    opportunity_id: int,
    now: datetime | None = None,
) -> dict:
    """Compare a job's requirements with the student's global skill profile.

    Worked out on every read, so it always reflects the latest evidence.
    """
    get_opportunity_for_user(db, user_id, opportunity_id)
    requirements = _load_requirements(db, opportunity_id)
    snapshots = get_skill_snapshots(
        db,
        user_id,
        {link.skill_id for item in requirements for link in item.skill_links},
        now=now,
    )

    items, counted = [], []
    for requirement in requirements:
        skills = []
        for link in requirement.skill_links:
            snapshot = snapshots[link.skill_id]
            skills.append(
                {**snapshot, "status": skill_status(snapshot["proficiency_band"])}
            )
        # "Build services on PostgreSQL" is work, and knowing SQL does not prove it.
        # Such a skill is shown and can be studied, but it decides nothing, unless
        # the student linked it.
        is_only_mentioned = requirement.kind == "responsibility" and all(
            link.origin == "alias" for link in requirement.skill_links
        )
        decisive = [] if is_only_mentioned else skills
        if requirement.kind != "qualification":
            counted.append(
                Requirement(
                    requirement.id,
                    requirement.importance,
                    requirement.skill_match,
                    {skill["skill_id"]: skill["status"] for skill in decisive},
                )
            )
        items.append(
            {
                "requirement_id": requirement.id,
                "kind": requirement.kind,
                "importance": requirement.importance,
                "text": requirement.text,
                "skill_match": requirement.skill_match,
                "status": requirement_status(
                    (skill["status"] for skill in decisive), requirement.skill_match
                ),
                "counts_towards_readiness": requirement.kind != "qualification",
                "skills": skills,
            }
        )

    parts = count_separately(counted)
    readiness = compute_readiness(parts)

    def counts(importance: str) -> dict[str, int]:
        statuses = [status for matters, status in parts if matters == importance]
        return {
            status: statuses.count(status)
            for status in (MET, GAP, UNVERIFIED, UNMAPPED)
        }

    return {
        "opportunity_id": opportunity_id,
        "coverage_percentage": readiness.coverage_percentage,
        "readiness_percentage": readiness.readiness_percentage,
        "minimum_coverage_for_readiness": MIN_COVERAGE_FOR_READINESS,
        "required": counts("required"),
        "preferred": counts("preferred"),
        "items": items,
    }
