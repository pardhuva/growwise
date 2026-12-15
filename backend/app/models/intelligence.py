from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class StudentSkillState(Base):
    """Current evolving skill-level intelligence record per student and skill.

    Note: `confidence_score` and `confidence_level` persisted on this table
    are write-time snapshots recorded at the last evidence update. Because
    evidence freshness decays with wall-clock time without background jobs,
    API endpoints and future AI agents must consume intelligence through
    `app.services.intelligence_service`, which dynamically computes
    freshness-adjusted confidence against `now` as the single source of truth.
    """

    __tablename__ = "student_skill_states"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_id", name="uq_student_skill_state"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    proficiency_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    proficiency_band: Mapped[str] = mapped_column(
        String(30),
        default="untested",
        nullable=False,
    )
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_level: Mapped[str] = mapped_column(
        String(20),
        default="low",
        nullable=False,
    )
    evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    graded_questions_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    correct_questions_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    # Difficulty-weighted evidence. NULL until the state is next recomputed.
    evidence_units: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_assessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User")
    skill = relationship("Skill")


class LearningEvidence(Base):
    """Append-only ledger of assessment, practice, tutor, and activity evidence."""

    __tablename__ = "learning_evidence"
    __table_args__ = (
        Index(
            "uq_learning_evidence_with_topic",
            "user_id",
            "source_type",
            "source_id",
            "skill_id",
            "topic_id",
            unique=True,
            postgresql_where=text("source_id IS NOT NULL AND topic_id IS NOT NULL"),
            sqlite_where=text("source_id IS NOT NULL AND topic_id IS NOT NULL"),
        ),
        Index(
            "uq_learning_evidence_without_topic",
            "user_id",
            "source_type",
            "source_id",
            "skill_id",
            unique=True,
            postgresql_where=text("source_id IS NOT NULL AND topic_id IS NULL"),
            sqlite_where=text("source_id IS NOT NULL AND topic_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    topic_id: Mapped[int | None] = mapped_column(
        ForeignKey("topics.id"),
        nullable=True,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    affects_proficiency: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    evidence_weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    questions_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    questions_correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    user = relationship("User")
    skill = relationship("Skill")
    topic = relationship("Topic")
    questions = relationship(
        "LearningEvidenceQuestion",
        back_populates="evidence",
        order_by="LearningEvidenceQuestion.id",
    )


class LearningEvidenceQuestion(Base):
    """One question a student met in an evidence event, whether or not it counts.

    `counts_as_evidence` is false for blank answers and repeated questions. The
    partial unique index guarantees a question counts at most once per student,
    whichever feature asked it.
    """

    __tablename__ = "learning_evidence_questions"
    __table_args__ = (
        UniqueConstraint("evidence_id", "question_id", name="uq_evidence_question"),
        Index(
            "uq_evidence_question_counted_once",
            "user_id",
            "question_id",
            unique=True,
            postgresql_where=text("counts_as_evidence"),
            sqlite_where=text("counts_as_evidence"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_id: Mapped[int] = mapped_column(
        ForeignKey("learning_evidence.id"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    difficulty: Mapped[str] = mapped_column(String(30), nullable=False)
    # NULL means the question was left blank.
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    counts_as_evidence: Mapped[bool] = mapped_column(Boolean, nullable=False)

    evidence = relationship("LearningEvidence", back_populates="questions")
    question = relationship("Question")


class SkillProgressHistory(Base):
    """Historical log of skill proficiency and confidence transitions over time."""

    __tablename__ = "skill_progress_history"
    __table_args__ = (
        Index(
            "uq_skill_progress_source",
            "user_id",
            "skill_id",
            "source_type",
            "source_id",
            unique=True,
            postgresql_where=text("source_id IS NOT NULL"),
            sqlite_where=text("source_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    previous_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    new_score: Mapped[float] = mapped_column(Float, nullable=False)
    previous_band: Mapped[str] = mapped_column(String(30), nullable=False)
    new_band: Mapped[str] = mapped_column(String(30), nullable=False)
    confidence_after: Mapped[float] = mapped_column(Float, nullable=False)
    summary_reason: Mapped[str] = mapped_column(String(255), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    user = relationship("User")
    skill = relationship("Skill")
