from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


# Where the application stands. Separate from readiness: a student can be ready
# and not have applied, or have applied with gaps left.
CLOSED_STATUSES = ("selected", "rejected", "withdrawn")


class Opportunity(Base):
    """A job a student is preparing for.

    Deliberately has no link to career tracks or skill states: skills belong to
    the student, while requirements will belong to the opportunity. Analysis
    status and readiness are derived from other records, so they are not stored
    here.
    """

    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # The student's own text. Extraction must read it, never rewrite it.
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    job_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    application_status: Mapped[str] = mapped_column(
        String(20),
        default="interested",
        server_default="interested",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User")
    requirements = relationship(
        "OpportunityRequirement",
        order_by="OpportunityRequirement.id",
        cascade="all, delete-orphan",
    )
