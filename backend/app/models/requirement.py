from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class OpportunityRequirement(Base):
    """One thing a job asks for, confirmed by the student.

    Holds no proficiency or status: both are worked out when read, from the
    student's global skill profile.
    """

    __tablename__ = "opportunity_requirements"

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "skill", "responsibility" or "qualification".
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    # "required" or "preferred".
    importance: Mapped[str] = mapped_column(String(20), nullable=False)
    text: Mapped[str] = mapped_column(String(300), nullable=False)
    # "all" when every mapped skill is needed, "any" for "Django or FastAPI".
    skill_match: Mapped[str] = mapped_column(
        String(10), default="all", nullable=False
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

    skill_links = relationship(
        "RequirementSkill",
        back_populates="requirement",
        order_by="RequirementSkill.id",
        cascade="all, delete-orphan",
    )


class RequirementSkill(Base):
    """Links a requirement to a catalog skill. No links means it is unmapped."""

    __tablename__ = "requirement_skills"
    __table_args__ = (
        UniqueConstraint("requirement_id", "skill_id", name="uq_requirement_skill"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("opportunity_requirements.id", ondelete="CASCADE"),
        nullable=False,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # "alias" when matched from the text, "student" when chosen by the student.
    origin: Mapped[str] = mapped_column(String(20), nullable=False)

    requirement = relationship("OpportunityRequirement", back_populates="skill_links")
    skill = relationship("Skill")
