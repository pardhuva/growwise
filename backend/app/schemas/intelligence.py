from datetime import datetime

from pydantic import BaseModel


class IntelligenceSummaryCounts(BaseModel):
    total_skills: int
    strong_count: int
    moderate_count: int
    developing_count: int
    needs_improvement_count: int
    insufficient_evidence_count: int
    untested_count: int


class StudentSkillStateResponse(BaseModel):
    """Skill intelligence snapshot served with dynamically freshness-adjusted confidence."""

    skill_id: int
    skill_slug: str
    skill_name: str
    skill_scope: str | None = None
    # None when untested or when there is not enough evidence for a percentage.
    proficiency_score: float | None = None
    proficiency_band: str
    is_provisional: bool
    confidence_score: float
    confidence_level: str
    freshness_status: str
    evidence_count: int
    graded_questions_count: int
    correct_questions_count: int
    last_assessed_at: datetime | None = None
    last_activity_at: datetime | None = None
    weak_topics: list[str]


class SkillIntelligenceOverviewResponse(BaseModel):
    summary: IntelligenceSummaryCounts
    skills: list[StudentSkillStateResponse]


class TopicEvidenceResponse(BaseModel):
    topic_id: int
    topic_name: str
    questions_total: int
    questions_correct: int
    questions_incorrect: int
    sessions_with_mistakes: int
    multiple_mistakes_in_session: bool
    accuracy_percentage: float | None = None
    repeated_mistakes: bool
    needs_revision: bool
    last_practiced_at: datetime


class LearningEvidenceResponse(BaseModel):
    id: int
    topic_id: int | None = None
    topic_name: str | None = None
    source_type: str
    source_id: int | None = None
    affects_proficiency: bool
    questions_total: int
    questions_correct: int
    score_percentage: float | None = None
    recorded_at: datetime


class SkillProgressHistoryResponse(BaseModel):
    id: int
    skill_id: int
    skill_name: str
    source_type: str
    source_id: int | None = None
    previous_score: float | None = None
    new_score: float | None = None
    previous_band: str
    new_band: str
    confidence_after: float
    summary_reason: str
    recorded_at: datetime


class SkillIntelligenceDetailResponse(BaseModel):
    skill: StudentSkillStateResponse
    topic_evidence: list[TopicEvidenceResponse]
    recent_evidence: list[LearningEvidenceResponse]
    progress_history: list[SkillProgressHistoryResponse]


class ProgressHistoryOverviewResponse(BaseModel):
    summary: IntelligenceSummaryCounts
    history: list[SkillProgressHistoryResponse]


class RevisionRecommendationResponse(BaseModel):
    skill_id: int
    skill_name: str
    proficiency_band: str
    proficiency_score: float | None = None
    confidence_level: str
    freshness_status: str
    priority_level: str
    focus_topics: list[str]
    reason: str
