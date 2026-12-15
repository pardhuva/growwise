"""New assessments should prefer questions the student has not been graded on."""

import pytest
from sqlalchemy.orm import Session

from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.models.catalog import CareerField, TechnologyPath
from app.models.user import User
from app.schemas.assessment import (
    AnswerSubmissionItem,
    AssessmentCreateRequest,
    AssessmentSubmitRequest,
)
from app.services.assessment_service import (
    create_assessment_for_user,
    submit_assessment_answers,
)

# The FastAPI path maps 10 skills with 3 seeded questions each.
SKILLS = 10
QUESTIONS_PER_SKILL = 3


@pytest.fixture()
def take(db_session: Session):
    """Return a function that takes an assessment and returns its question IDs."""
    seed_assessment_catalog(db_session)
    field = db_session.query(CareerField).filter_by(slug="backend-engineering").one()
    path = db_session.query(TechnologyPath).filter_by(slug="python-fastapi").one()

    def _take(email: str = "student@example.com") -> list[int]:
        user = db_session.query(User).filter_by(email=email).first()
        if user is None:
            user = User(name="Student", email=email)
            db_session.add(user)
            db_session.commit()
        assessment = create_assessment_for_user(
            db_session,
            user.id,
            AssessmentCreateRequest(
                career_field_id=field.id,
                technology_path_id=path.id,
                question_count=SKILLS,
            ),
        )
        question_ids = [q.question_id for q in assessment.questions]
        submit_assessment_answers(
            db_session,
            user.id,
            assessment.id,
            AssessmentSubmitRequest(
                answers=[
                    AnswerSubmissionItem(
                        assessment_question_id=q.id, submitted_answer="wrong"
                    )
                    for q in assessment.questions
                ]
            ),
        )
        return question_ids

    return _take


def test_second_assessment_uses_only_unseen_questions(take):
    first, second = take(), take()

    assert set(first).isdisjoint(second)


def test_every_question_is_used_before_any_repeat(take):
    asked = [qid for _ in range(QUESTIONS_PER_SKILL) for qid in take()]

    assert len(set(asked)) == SKILLS * QUESTIONS_PER_SKILL


def test_assessment_is_still_created_when_every_question_has_been_seen(take):
    for _ in range(QUESTIONS_PER_SKILL):
        take()

    assert len(take()) == SKILLS


def test_other_students_do_not_affect_selection(take):
    first_student = take("a@example.com")

    assert take("b@example.com") == first_student
