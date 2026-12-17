from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class SuggestionRun(Base):
    """One search for requirements in a job description."""

    __tablename__ = "suggestion_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "running", "completed" or "failed".
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    # "rules" or "rules_and_ai".
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    # The version of the prompt, the rules and the splitting.
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    # A copy of the job description, so a later edit cannot move the quotes.
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    # Lines that nothing could judge, so the student must read them.
    unchecked_lines: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    suggestions = relationship(
        "RequirementSuggestion",
        back_populates="run",
        order_by="RequirementSuggestion.source_start",
        cascade="all, delete-orphan",
    )


class RequirementSuggestion(Base):
    """A line that may be a requirement. It counts for nothing by itself.

    Only a student's confirmation creates an `OpportunityRequirement`.
    """

    __tablename__ = "requirement_suggestions"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("suggestion_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Where the quote is in the run's source text. The end is not included.
    source_start: Mapped[int] = mapped_column(Integer, nullable=False)
    source_end: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    importance: Mapped[str] = mapped_column(String(20), nullable=False)
    # "rule" or "ai".
    found_by: Mapped[str] = mapped_column(String(10), nullable=False)
    # "pending", "added" or "dismissed". Only the student changes it.
    decision: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # What the student added. Empty again if they later remove it.
    requirement_id: Mapped[int | None] = mapped_column(
        ForeignKey("opportunity_requirements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    run = relationship("SuggestionRun", back_populates="suggestions")

    @property
    def quote(self) -> str:
        return self.run.source_text[self.source_start : self.source_end]
