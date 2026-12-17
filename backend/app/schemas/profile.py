from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentProfileBase(BaseModel):
    """Shared validation fields for student profile creation and updates."""

    college: str | None = Field(default=None, max_length=255)
    degree: str | None = Field(default=None, max_length=100)
    branch: str | None = Field(default=None, max_length=100)
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    career_goal: str | None = Field(default=None, max_length=100)
    experience_level: str | None = Field(default=None, max_length=50)
    career_field_id: int | None = Field(default=None, ge=1)
    technology_path_id: int | None = Field(default=None, ge=1)
    daily_study_minutes: int | None = Field(default=None, ge=15, le=720)

    @field_validator(
        "college",
        "degree",
        "branch",
        "career_goal",
        "experience_level",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned if cleaned else None
        return value


class StudentProfileCreate(StudentProfileBase):
    """Request payload for creating the authenticated user's profile."""


class StudentProfileUpdate(StudentProfileBase):
    """Request payload for updating the authenticated user's profile."""


class StudentProfileResponse(StudentProfileBase):
    """Serialized student profile returned by profile endpoints."""

    id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)
