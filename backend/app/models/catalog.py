from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class CareerField(Base):
    __tablename__ = "career_fields"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    technology_paths = relationship(
        "TechnologyPath",
        back_populates="career_field",
        cascade="all, delete-orphan",
    )
    field_skills = relationship(
        "CareerFieldSkill",
        back_populates="career_field",
        cascade="all, delete-orphan",
    )


class TechnologyPath(Base):
    __tablename__ = "technology_paths"
    __table_args__ = (
        UniqueConstraint("career_field_id", "slug", name="uq_tech_path_field_slug"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    career_field_id: Mapped[int] = mapped_column(
        ForeignKey("career_fields.id"),
        nullable=False,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    career_field = relationship("CareerField", back_populates="technology_paths")
    path_skills = relationship(
        "TechnologyPathSkill",
        back_populates="technology_path",
        cascade="all, delete-orphan",
    )


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    topics = relationship(
        "Topic",
        back_populates="skill",
        cascade="all, delete-orphan",
    )
    questions = relationship("Question", back_populates="skill")
    aliases = relationship(
        "SkillAlias",
        back_populates="skill",
        cascade="all, delete-orphan",
    )


class SkillAlias(Base):
    """Another name job descriptions use for a skill, in lower case."""

    __tablename__ = "skill_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    # Unique across all skills, so one name can never mean two skills.
    alias: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    skill = relationship("Skill", back_populates="aliases")


class CareerFieldSkill(Base):
    __tablename__ = "career_field_skills"
    __table_args__ = (
        UniqueConstraint("career_field_id", "skill_id", name="uq_career_field_skill"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    career_field_id: Mapped[int] = mapped_column(
        ForeignKey("career_fields.id"),
        nullable=False,
        index=True,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    is_core: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    career_field = relationship("CareerField", back_populates="field_skills")
    skill = relationship("Skill")


class TechnologyPathSkill(Base):
    __tablename__ = "technology_path_skills"
    __table_args__ = (
        UniqueConstraint("technology_path_id", "skill_id", name="uq_tech_path_skill"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    technology_path_id: Mapped[int] = mapped_column(
        ForeignKey("technology_paths.id"),
        nullable=False,
        index=True,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    technology_path = relationship("TechnologyPath", back_populates="path_skills")
    skill = relationship("Skill")


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("skill_id", "slug", name="uq_topic_skill_slug"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    skill = relationship("Skill", back_populates="topics")
    questions = relationship("Question", back_populates="topic")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id"),
        nullable=False,
        index=True,
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id"),
        nullable=False,
        index=True,
    )
    question_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[dict[str, str]] | None] = mapped_column(JSON, nullable=True)
    correct_answer: Mapped[str] = mapped_column(String(255), nullable=False)
    accepted_answers: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    skill = relationship("Skill", back_populates="questions")
    topic = relationship("Topic", back_populates="questions")
