from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.requirement import RequirementStatus, SkillId


class AssessmentSelectionRequest(BaseModel):
    """Choices that decide which questions an assessment contains."""

    career_field_id: int = Field(..., ge=1)
    technology_path_id: int = Field(..., ge=1)
    experience_level: Literal["beginner", "intermediate", "advanced"] | None = None
    question_count: int = Field(default=12, ge=6, le=30)

    @field_validator("experience_level", mode="before")
    @classmethod
    def normalize_experience_level(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip().lower()
            return cleaned if cleaned else None
        return value


class AssessmentCreateRequest(AssessmentSelectionRequest):
    """Payload to start a new assessment for the authenticated student."""

    force_new: bool = False


class TargetedAssessmentRequest(BaseModel):
    """Payload to start an assessment of one opportunity's skills."""

    # None lets the server choose: unverified skills first, then gaps.
    skill_ids: list[SkillId] | None = Field(default=None, min_length=1, max_length=50)
    experience_level: Literal["beginner", "intermediate", "advanced"] | None = None
    force_new: bool = False


class TargetedSkillResponse(BaseModel):
    skill_id: int
    skill_name: str
    importance: str
    status: RequirementStatus
    decision: Literal["included", "already_met", "no_new_questions", "over_limit"]
    planned_questions: int
    # False when the bank has too few questions to show a level for this skill.
    can_reach_level: bool
    # Questions on this skill whose answers the student has not been shown.
    new_questions_left: int

    model_config = ConfigDict(from_attributes=True)


class TargetedPreviewResponse(BaseModel):
    """What a targeted assessment started now would cover."""

    total_questions: int
    skills: list[TargetedSkillResponse]


class AssessmentPreviewResponse(BaseModel):
    """What the student would get if they started this assessment now."""

    # Can be lower than requested when the question bank is small.
    total_questions: int
    repeated_questions_count: int
    targeted_skills_count: int
    # Enough new questions for a level, if the student answers all of them.
    skills_measured: list[str]
    # Included, but the question bank is too small to show a level.
    skills_with_too_few_questions: list[str]
    # Nothing new on these this time. A later assessment can cover them.
    skills_not_covered: list[str]


class QuestionOptionSchema(BaseModel):
    key: str
    text: str


class AssessmentQuestionPublicResponse(BaseModel):
    """Student-facing assessment question without answer keys."""

    id: int
    order_index: int
    skill_id: int
    skill_name: str
    skill_scope: str
    topic_id: int
    topic_name: str
    question_type: str
    difficulty: str
    prompt: str
    options: list[QuestionOptionSchema] | None = None
    # The student has already been shown this question's answer.
    is_repeat: bool
    # What the student has answered so far, before submitting.
    draft_answer: str | None = None


class AssessmentSummaryResponse(BaseModel):
    """Overview metadata and score summary for an assessment."""

    id: int
    career_field_id: int | None = None
    career_field_name: str | None = None
    technology_path_id: int | None = None
    technology_path_name: str | None = None
    # Set for targeted assessments. The id is cleared if the job is deleted.
    opportunity_id: int | None = None
    focus_label: str | None = None
    experience_level: str
    attempt_number: int
    status: str
    total_questions: int
    correct_count: int
    score_percentage: float | None = None
    started_at: datetime
    submitted_at: datetime | None = None


class AssessmentDetailResponse(AssessmentSummaryResponse):
    """Assessment metadata paired with ordered student-facing questions."""

    repeated_questions_count: int
    questions: list[AssessmentQuestionPublicResponse]


class AnswerSubmissionItem(BaseModel):
    assessment_question_id: int = Field(..., ge=1)
    submitted_answer: str | None = Field(default=None, max_length=255)


class AssessmentAnswersRequest(BaseModel):
    """Answers to one or more different questions of an assessment."""

    answers: list[AnswerSubmissionItem] = Field(..., min_length=1)

    @field_validator("answers")
    @classmethod
    def ensure_unique_question_ids(
        cls,
        answers: list[AnswerSubmissionItem],
    ) -> list[AnswerSubmissionItem]:
        seen: set[int] = set()
        for item in answers:
            if item.assessment_question_id in seen:
                raise ValueError(
                    f"Duplicate answer submitted for question {item.assessment_question_id}."
                )
            seen.add(item.assessment_question_id)
        return answers


class AssessmentSubmitRequest(AssessmentAnswersRequest):
    """Submitted answers for an in-progress assessment."""


class DraftAnswersRequest(AssessmentAnswersRequest):
    """Answers to keep for later. Questions left out are not changed."""


class SkillResultResponse(BaseModel):
    skill_id: int
    skill_name: str
    skill_scope: str
    total_questions: int
    correct_count: int
    # The counts above describe the attempt. The percentage and band use only the
    # new, answered questions; None when there are too few to support one.
    score_percentage: float | None = None
    evidence_questions_count: int
    evidence_correct_count: int
    proficiency_band: str
    is_provisional: bool
    is_gap: bool


class QuestionReviewResponse(BaseModel):
    assessment_question_id: int
    order_index: int
    skill_name: str
    topic_name: str
    difficulty: str
    question_type: str
    prompt: str
    options: list[QuestionOptionSchema] | None = None
    submitted_answer: str | None = None
    correct_answer: str
    is_correct: bool
    is_repeat: bool
    explanation: str | None = None


class SkillGapReportResponse(BaseModel):
    overall_proficiency_band: str
    common_skills_score: float | None = None
    path_specific_skills_score: float | None = None
    strong_skills: list[str]
    moderate_skills: list[str]
    developing_skills: list[str]
    gap_skills: list[str]
    insufficient_evidence_skills: list[str]
    untested_skills: list[str]
    recommended_next_steps: list[str]


class AssessmentResultResponse(BaseModel):
    assessment: AssessmentSummaryResponse
    skill_results: list[SkillResultResponse]
    skill_gap_report: SkillGapReportResponse
    question_reviews: list[QuestionReviewResponse]

    model_config = ConfigDict(from_attributes=True)
