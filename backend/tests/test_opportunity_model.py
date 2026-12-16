from datetime import date, datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.user import User


def _user(db: Session, email: str = "student@example.com") -> User:
    user = User(name="Student", email=email, password_hash="unused")
    db.add(user)
    db.commit()
    return user


def _opportunity(user_id: int, **overrides) -> Opportunity:
    values = {
        "user_id": user_id,
        "title": "Backend Engineer",
        "company_name": "Acme",
        "job_description": "Build APIs.\n\n- Python\n- PostgreSQL",
    }
    return Opportunity(**(values | overrides))


def test_optional_details_default_to_empty_and_text_is_kept_exactly(
    db_session: Session,
):
    user = _user(db_session)
    opportunity = _opportunity(user.id)
    db_session.add(opportunity)
    db_session.commit()
    db_session.refresh(opportunity)

    assert opportunity.application_deadline is None
    assert opportunity.job_url is None
    assert opportunity.job_description == "Build APIs.\n\n- Python\n- PostgreSQL"
    assert opportunity.created_at is not None
    assert opportunity.updated_at is not None


def test_student_can_keep_several_opportunities_including_reposts(
    db_session: Session,
):
    user = _user(db_session)
    db_session.add_all(
        [
            _opportunity(user.id, application_deadline=date(2027, 1, 31)),
            _opportunity(user.id),
            _opportunity(user.id, company_name="Globex"),
        ]
    )
    db_session.commit()

    assert db_session.query(Opportunity).filter_by(user_id=user.id).count() == 3


@pytest.mark.parametrize(
    "field", ["user_id", "title", "company_name", "job_description"]
)
def test_required_fields_cannot_be_null(db_session: Session, field: str):
    user = _user(db_session)
    opportunity = _opportunity(user.id)
    setattr(opportunity, field, None)
    db_session.add(opportunity)

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_editing_moves_updated_at_but_not_created_at(db_session: Session):
    user = _user(db_session)
    original = datetime(2026, 1, 1, tzinfo=timezone.utc)
    opportunity = _opportunity(user.id, created_at=original, updated_at=original)
    db_session.add(opportunity)
    db_session.commit()

    opportunity.title = "Senior Backend Engineer"
    db_session.commit()
    db_session.refresh(opportunity)

    # SQLite drops the timezone, so compare dates only.
    assert opportunity.created_at.date() == original.date()
    assert opportunity.updated_at.date() > original.date()


def test_opportunity_depends_only_on_its_owner():
    """Guards the separation from career tracks and global skill profiles."""
    targets = {
        key.column.table.name for key in Opportunity.__table__.foreign_keys
    }
    assert targets == {"users"}
