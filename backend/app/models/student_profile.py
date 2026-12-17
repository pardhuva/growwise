
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    college: Mapped[str | None] = mapped_column(String(255), nullable=True)

    degree: Mapped[str | None] = mapped_column(String(100), nullable=True)

    branch: Mapped[str | None] = mapped_column(String(100), nullable=True)

    graduation_year: Mapped[int | None] = mapped_column(nullable=True)

    career_goal: Mapped[str | None] = mapped_column(String(100), nullable=True)

    experience_level: Mapped[str | None] = mapped_column(String(50), nullable=True)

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

    daily_study_minutes: Mapped[int | None] = mapped_column(nullable=True)

    user = relationship(
        "User",
        back_populates="student_profile"
    )
    career_field = relationship("CareerField")
    technology_path = relationship("TechnologyPath")
