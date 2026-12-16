from pydantic import BaseModel, ConfigDict


class CareerFieldResponse(BaseModel):
    """Summary of an available career field."""

    id: int
    slug: str
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class TechnologyPathResponse(BaseModel):
    """Summary of a technology path within a career field."""

    id: int
    career_field_id: int
    slug: str
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class TopicResponse(BaseModel):
    """Topic belonging to a skill."""

    id: int
    slug: str
    name: str
    description: str | None = None
    display_order: int

    model_config = ConfigDict(from_attributes=True)


class SkillResponse(BaseModel):
    """A catalog skill, without its topics."""

    id: int
    slug: str
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class SkillWithTopicsResponse(BaseModel):
    """Skill with its scope (common vs path_specific) and child topics."""

    id: int
    slug: str
    name: str
    description: str | None = None
    skill_scope: str
    topics: list[TopicResponse]


class TechnologyPathSkillsResponse(BaseModel):
    """Full common + path-specific skill tree for a technology path."""

    career_field: CareerFieldResponse
    technology_path: TechnologyPathResponse
    common_skills: list[SkillWithTopicsResponse]
    path_specific_skills: list[SkillWithTopicsResponse]
