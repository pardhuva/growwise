from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class AgentRun(Base):
    """One coordinated pass of the agents over a student's job."""

    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "running", "completed", "partial" or "failed".
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    steps = relationship(
        "AgentStep",
        back_populates="run",
        order_by="AgentStep.id",
        cascade="all, delete-orphan",
    )


class AgentStep(Base):
    """One piece of work by one agent, and how it ended.

    Holds practice and advice only. Nothing here is evidence of proficiency.
    """

    __tablename__ = "agent_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "opportunity", "planning", "learning" or "interview".
    agent: Mapped[str] = mapped_column(String(20), nullable=False)
    # "analyse", "plan", "explain", "ask" or "evaluate".
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    # "pending", "running", "completed", "partial", "failed" or "skipped".
    # "partial" means that the facts are there, but the model's part is not.
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    # Why the model's part is missing: "timeout", "unavailable", "busy",
    # "invalid_output", "interrupted" or "error".
    error: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # The model that wrote text for this step, if any did.
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # What the student asked or answered.
    input_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # The agent's output, checked against its contract before it is saved.
    output_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    run = relationship("AgentRun", back_populates="steps")
