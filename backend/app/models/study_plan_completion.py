from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class StudyPlanTaskCompletion(Base):
    """Persists whether a student has marked a job's study-plan task complete.

    Tracks preparation progress only. Completing a study task must never mutate
    verified skill proficiency, confidence, or learning evidence.
    """

    __tablename__ = "study_plan_task_completions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "opportunity_id",
            "task_key",
            name="uq_study_plan_task_completion",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_key: Mapped[str] = mapped_column(String(80), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
