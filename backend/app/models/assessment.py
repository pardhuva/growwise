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
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        Index(
            "uq_assessments_active_track",
            "user_id",
            "career_field_id",
            "technology_path_id",
            unique=True,
            postgresql_where=text("status = 'in_progress'"),
            sqlite_where=text("status = 'in_progress'"),
        ),
        Index(
            "uq_assessments_active_opportunity",
            "opportunity_id",
            unique=True,
            postgresql_where=text("status = 'in_progress'"),
            sqlite_where=text("status = 'in_progress'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    # Set together for track assessments, and both empty for targeted ones.
    career_field_id: Mapped[int | None] = mapped_column(
        ForeignKey("career_fields.id"),
        nullable=True,
        index=True,
    )
    technology_path_id: Mapped[int | None] = mapped_column(
        ForeignKey("technology_paths.id"),
        nullable=True,
        index=True,
    )
    # Cleared when the job is deleted. The assessment and its evidence stay.
    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # What a targeted assessment was for; empty for track assessments.
    focus_label: Mapped[str | None] = mapped_column(String(410), nullable=True)
    experience_level: Mapped[str] = mapped_column(String(50), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30),
        default="in_progress",
        nullable=False,
        index=True,
    )
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    user = relationship("User")
    career_field = relationship("CareerField")
    technology_path = relationship("TechnologyPath")
    questions = relationship(
        "AssessmentQuestion",
        back_populates="assessment",
        order_by="AssessmentQuestion.order_index",
        cascade="all, delete-orphan",
    )
    answers = relationship(
        "StudentAnswer",
        back_populates="assessment",
        cascade="all, delete-orphan",
    )
    skill_results = relationship(
        "SkillAssessmentResult",
        back_populates="assessment",
        cascade="all, delete-orphan",
    )


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_assessment_question"),
        UniqueConstraint("assessment_id", "order_index", name="uq_assessment_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id"),
        nullable=False,
    )
    skill_scope: Mapped[str] = mapped_column(String(30), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    question_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), nullable=False)
    prompt_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    options_snapshot: Mapped[list[dict[str, str]] | None] = mapped_column(
        JSON,
        nullable=True,
    )
    correct_answer_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    accepted_answers_snapshot: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
    )
    explanation_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Saved while the student works, and cleared on submission. It is never
    # graded or used as evidence: only a submitted answer is.
    draft_answer: Mapped[str | None] = mapped_column(String(255), nullable=True)

    assessment = relationship("Assessment", back_populates="questions")
    question = relationship("Question")
    skill = relationship("Skill")
    topic = relationship("Topic")
    student_answer = relationship(
        "StudentAnswer",
        back_populates="assessment_question",
        uselist=False,
    )


class StudentAnswer(Base):
    __tablename__ = "student_answers"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id",
            "assessment_question_id",
            name="uq_student_answer_question",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id"),
        nullable=False,
        index=True,
    )
    assessment_question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id"),
        nullable=False,
        index=True,
    )
    submitted_answer: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    assessment = relationship("Assessment", back_populates="answers")
    assessment_question = relationship(
        "AssessmentQuestion",
        back_populates="student_answer",
    )


class SkillAssessmentResult(Base):
    __tablename__ = "skill_assessment_results"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id",
            "skill_id",
            name="uq_skill_assessment_result",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id"),
        nullable=False,
        index=True,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    skill_scope: Mapped[str] = mapped_column(String(30), nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    score_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    proficiency_band: Mapped[str] = mapped_column(String(30), nullable=False)
    is_gap: Mapped[bool] = mapped_column(Boolean, nullable=False)

    assessment = relationship("Assessment", back_populates="skill_results")
    skill = relationship("Skill")
