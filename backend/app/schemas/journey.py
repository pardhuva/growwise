from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class PlanTopicResponse(BaseModel):
    name: str
    # The student's recent answers on this topic were wrong.
    needs_revision: bool


class PlanStepResponse(BaseModel):
    skill_id: int
    skill_name: str
    importance: str
    proficiency_band: str
    proficiency_score: float | None
    minutes: int
    starts_on: date
    ends_on: date
    fits: bool
    # False when every question on this skill has been used, so studying it
    # cannot show up as a better level until new questions are added.
    can_measure_again: bool
    task_key: str
    is_completed: bool = False
    completed_at: datetime | None = None
    topics: list[PlanTopicResponse]


class PreparationPlanResponse(BaseModel):
    """What to study for one job. Worked out on every read, never stored."""

    has_requirements: bool
    deadline: date | None
    daily_minutes: int
    # True when the student has not said how much time they have.
    uses_default_minutes: bool
    needed_minutes: int
    available_minutes: int | None
    completed_tasks_count: int = 0
    total_tasks_count: int = 0
    progress_percentage: float = 0.0
    steps: list[PlanStepResponse]
    # Not enough evidence to judge, so these are assessed before being planned.
    skills_to_assess: list[str]
    # False when the question bank has nothing new on those skills.
    can_assess: bool
    # Requirements no skill covers. The student prepares for these alone.
    uncovered_requirements: list[str]


class DashboardOpportunityResponse(BaseModel):
    id: int
    title: str
    company_name: str
    application_deadline: date | None
    application_status: str
    coverage_percentage: float | None
    readiness_percentage: float | None
    met_count: int
    total_count: int
    unverified_count: int
    unmapped_count: int
    completed_tasks_count: int = 0
    total_tasks_count: int = 0
    progress_percentage: float | None = None
    state: Literal[
        "no_requirements",
        "has_gaps",
        "not_enough_evidence",
        "not_fully_covered",
        "verified_ready",
    ]


class DashboardSkillsResponse(BaseModel):
    """The global skill profile. Only skills with enough evidence have a level."""

    demonstrated: int
    needs_work: int
    not_enough_evidence: int


class NextStepResponse(BaseModel):
    kind: Literal[
        "complete_profile",
        "resume_assessment",
        "add_opportunity",
        "add_requirements",
        "assess_job",
        "study_skill",
        # Nothing left to do here, but not everything could be confirmed.
        "check_yourself",
        # Every requirement that Growwise can judge is met.
        "apply",
        "take_first_assessment",
    ]
    opportunity_id: int | None = None
    assessment_id: int | None = None
    # The job or assessment the step is about.
    label: str | None = None
    # The skills, or the requirements the student has to judge alone.
    detail: str | None = None
    # Only for `study_skill`: whether new questions are left to show progress.
    can_measure_again: bool | None = None


class DashboardResponse(BaseModel):
    active_opportunities_count: int
    # The most urgent ones only.
    opportunities: list[DashboardOpportunityResponse]
    skills: DashboardSkillsResponse
    completed_assessments_count: int
    # Most useful first.
    next_steps: list[NextStepResponse]


class StudyPlanTaskUpdateRequest(BaseModel):
    completed: bool


class StudyPlanTaskUpdateResponse(BaseModel):
    opportunity_id: int
    task_key: str
    is_completed: bool
    completed_at: datetime | None = None
    completed_tasks_count: int
    total_tasks_count: int
    progress_percentage: float
