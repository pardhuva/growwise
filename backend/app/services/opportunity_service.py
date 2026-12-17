from sqlalchemy.orm import Session, defer

from app.models.opportunity import Opportunity
from app.schemas.opportunity import OpportunityDetailResponse, OpportunityWrite


class OpportunityNotFoundError(Exception):
    """Raised when an opportunity is missing or belongs to another student."""


def create_opportunity_for_user(
    db: Session,
    user_id: int,
    data: OpportunityWrite,
) -> Opportunity:
    """Create an opportunity owned by `user_id`."""
    opportunity = Opportunity(user_id=user_id, **data.model_dump())
    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)
    return opportunity


def list_opportunities_for_user(
    db: Session,
    user_id: int,
    *,
    limit: int,
    offset: int,
) -> tuple[list[Opportunity], int]:
    """Return one page, newest first, and the student's total count."""
    owned = db.query(Opportunity).filter(Opportunity.user_id == user_id)
    total = owned.count()
    items = (
        owned.options(defer(Opportunity.job_description))
        # The id breaks ties, so no row repeats or goes missing between pages.
        .order_by(Opportunity.created_at.desc(), Opportunity.id.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    return items, total


def get_opportunity_for_user(
    db: Session,
    user_id: int,
    opportunity_id: int,
    *,
    for_update: bool = False,
) -> Opportunity:
    """Return the student's own opportunity, locking it if it will be changed.

    Without the lock, editing in one tab while deleting in another could fail
    with a server error instead of "not found".
    """
    query = db.query(Opportunity).filter(
        Opportunity.id == opportunity_id,
        Opportunity.user_id == user_id,
    )
    if for_update:
        query = query.with_for_update()
    opportunity = query.first()
    if opportunity is None:
        raise OpportunityNotFoundError("Opportunity not found.")
    return opportunity


def update_opportunity_for_user(
    db: Session,
    user_id: int,
    opportunity_id: int,
    data: OpportunityWrite,
) -> OpportunityDetailResponse:
    """Replace every editable field of the student's own opportunity."""
    opportunity = get_opportunity_for_user(
        db, user_id, opportunity_id, for_update=True
    )
    for field, value in data.model_dump().items():
        setattr(opportunity, field, value)
    db.flush()
    db.refresh(opportunity)
    # Built while the row is still locked: once committed, another request may
    # delete it before it can be read back.
    updated = OpportunityDetailResponse.model_validate(opportunity)
    db.commit()
    return updated


def set_application_status(
    db: Session,
    user_id: int,
    opportunity_id: int,
    application_status: str,
) -> None:
    """Record where the student's application stands."""
    opportunity = get_opportunity_for_user(
        db, user_id, opportunity_id, for_update=True
    )
    opportunity.application_status = application_status
    db.commit()


def delete_opportunity_for_user(
    db: Session,
    user_id: int,
    opportunity_id: int,
) -> None:
    """Permanently delete the student's own opportunity."""
    opportunity = get_opportunity_for_user(
        db, user_id, opportunity_id, for_update=True
    )
    db.delete(opportunity)
    db.commit()
