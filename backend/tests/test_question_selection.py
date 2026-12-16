"""New assessments prefer questions the student has not seen the answer to.

Rules, in order:
1. Every targeted skill gets a question: unseen if it has one, else a repeat.
2. Extra places go to unseen questions of any skill before any more repeats.
3. Repeats are marked, announced before starting, and never become evidence.
"""

from collections import Counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.question_bank import MORE_QUESTIONS
from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.models.assessment import Assessment
from app.models.catalog import CareerField, Question, Skill, TechnologyPath
from app.models.user import User
from app.schemas.assessment import (
    AnswerSubmissionItem,
    AssessmentCreateRequest,
    AssessmentSelectionRequest,
    AssessmentSubmitRequest,
)
from app.services.assessment_service import (
    create_assessment_for_user,
    get_assessment_results_data,
    preview_assessment_for_user,
    serialize_assessment_detail,
    submit_assessment_answers,
)
from app.services.intelligence_service import (
    AnsweredQuestion,
    get_student_skill_detail,
    record_learning_evidence,
)

# The FastAPI path maps 10 skills, kept to 3 questions each by the fixture.
SKILLS = 10
QUESTIONS_PER_SKILL = 3


class Catalog:
    """Takes assessments on the seeded FastAPI track."""

    def __init__(self, db: Session):
        self.db = db
        self.field = (
            db.query(CareerField).filter_by(slug="backend-engineering").one()
        )

    def student(self, email: str = "student@example.com") -> User:
        user = self.db.query(User).filter_by(email=email).first()
        if user is None:
            user = User(name="Student", email=email)
            self.db.add(user)
            self.db.commit()
        return user

    def request(self, count: int, path: str = "python-fastapi") -> dict:
        path_id = self.db.query(TechnologyPath).filter_by(slug=path).one().id
        return {
            "career_field_id": self.field.id,
            "technology_path_id": path_id,
            "question_count": count,
        }

    def start(
        self,
        count: int = SKILLS,
        *,
        email: str = "student@example.com",
        path: str = "python-fastapi",
        force_new: bool = False,
    ) -> Assessment:
        return create_assessment_for_user(
            self.db,
            self.student(email).id,
            AssessmentCreateRequest(**self.request(count, path), force_new=force_new),
        )

    def submit(self, assessment: Assessment, answer: str | None = "wrong") -> None:
        submit_assessment_answers(
            self.db,
            assessment.user_id,
            assessment.id,
            AssessmentSubmitRequest(
                answers=[
                    AnswerSubmissionItem(
                        assessment_question_id=q.id, submitted_answer=answer
                    )
                    for q in assessment.questions
                ]
            ),
        )

    def take(
        self, count: int = SKILLS, *, answer: str | None = "wrong", **kwargs
    ) -> Assessment:
        assessment = self.start(count, **kwargs)
        self.submit(assessment, answer)
        return assessment

    def preview(self, count: int = SKILLS) -> dict:
        return preview_assessment_for_user(
            self.db,
            self.student().id,
            AssessmentSelectionRequest(**self.request(count)),
        )

    def detail(self, assessment: Assessment) -> dict:
        return serialize_assessment_detail(self.db, assessment)

    def keep_questions(self, skill_slug: str, count: int) -> Skill:
        """Shrink one skill's bank to `count` active questions."""
        skill = self.db.query(Skill).filter_by(slug=skill_slug).one()
        questions = (
            self.db.query(Question)
            .filter_by(skill_id=skill.id)
            .order_by(Question.id)
            .all()
        )
        for question in questions[count:]:
            question.is_active = False
        self.db.commit()
        return skill


@pytest.fixture()
def catalog(db_session: Session) -> Catalog:
    seed_assessment_catalog(db_session)
    # A fixed size, so adding questions to the real bank never breaks these tests.
    db_session.query(Question).filter(
        Question.prompt.in_([q["prompt"] for q in MORE_QUESTIONS])
    ).delete()
    db_session.commit()
    return Catalog(db_session)


def _ids(assessment: Assessment) -> list[int]:
    return [q.question_id for q in assessment.questions]


def _repeats(detail: dict) -> list[dict]:
    return [q for q in detail["questions"] if q["is_repeat"]]


# Unseen questions come first


def test_second_assessment_uses_only_unseen_questions(catalog: Catalog):
    first, second = catalog.take(), catalog.take()

    assert set(_ids(first)).isdisjoint(_ids(second))


def test_every_question_is_used_before_any_repeat(catalog: Catalog):
    asked = [qid for _ in range(QUESTIONS_PER_SKILL) for qid in _ids(catalog.take())]

    assert len(set(asked)) == SKILLS * QUESTIONS_PER_SKILL


def test_questions_left_blank_in_a_submitted_assessment_are_seen(catalog: Catalog):
    """The results page reveals their answers too."""
    first, second = catalog.take(answer=None), catalog.take()

    assert set(_ids(first)).isdisjoint(_ids(second))


def test_abandoned_questions_are_not_seen(catalog: Catalog):
    abandoned = catalog.start()

    restarted = catalog.start(force_new=True)

    assert abandoned.status == "abandoned"
    assert _ids(restarted) == _ids(abandoned)
    assert catalog.detail(restarted)["repeated_questions_count"] == 0


def test_other_students_do_not_affect_selection(catalog: Catalog):
    first_student = catalog.take(email="a@example.com")

    second_student = catalog.start(email="b@example.com")

    assert _ids(second_student) == _ids(first_student)
    assert catalog.detail(second_student)["repeated_questions_count"] == 0


def test_questions_seen_on_another_track_are_not_asked_again(catalog: Catalog):
    django = catalog.take(path="python-django")

    fastapi = catalog.start()

    assert set(_ids(django)).isdisjoint(_ids(fastapi))


def test_questions_practised_elsewhere_are_seen(catalog: Catalog):
    question = catalog.start().questions[0]
    record_learning_evidence(
        catalog.db,
        user_id=catalog.student().id,
        skill_id=question.skill_id,
        topic_id=question.topic_id,
        source_type="practice_quiz",
        source_id=1,
        answers=[AnsweredQuestion(question.question_id, True)],
    )
    catalog.db.commit()

    assert question.question_id not in _ids(catalog.start(force_new=True))


# Every targeted skill stays represented


def test_exhausted_skill_is_represented_by_a_marked_repeat(catalog: Catalog):
    skill = catalog.keep_questions("fastapi", 1)
    first = catalog.take()

    second = catalog.start()

    detail = catalog.detail(second)
    assert len({q["skill_id"] for q in detail["questions"]}) == SKILLS
    assert [q["skill_id"] for q in _repeats(detail)] == [skill.id]
    assert detail["repeated_questions_count"] == 1
    assert len(set(_ids(first)) & set(_ids(second))) == 1


def test_extra_places_go_to_unseen_questions_before_more_repeats(catalog: Catalog):
    catalog.keep_questions("fastapi", 1)
    catalog.take()

    # 10 skills + 10 extra places; the other 9 skills have 18 unseen questions.
    detail = catalog.detail(catalog.start(19))

    assert len(_repeats(detail)) == 1
    assert detail["total_questions"] == 19


def test_repeats_fill_extra_places_once_the_track_is_exhausted(catalog: Catalog):
    catalog.take(30)

    assessment = catalog.start(12)

    detail = catalog.detail(assessment)
    assert detail["total_questions"] == detail["repeated_questions_count"] == 12
    assert len({q["skill_id"] for q in detail["questions"]}) == SKILLS
    assert len(set(_ids(assessment))) == 12


def test_short_assessments_reach_every_skill_over_time(catalog: Catalog):
    first, second = catalog.take(6), catalog.take(6)

    covered = Counter(q.skill_id for a in (first, second) for q in a.questions)
    assert len(covered) == SKILLS


def test_first_assessment_keeps_the_balanced_order(catalog: Catalog):
    scopes = [q.skill_scope for q in catalog.start(6).questions]

    assert scopes == ["common", "path_specific"] * 3


# Repeats are graded but are not evidence


def test_repeats_are_graded_without_adding_evidence(catalog: Catalog):
    skill = catalog.keep_questions("fastapi", 1)
    user_id = catalog.student().id

    def evidence() -> dict:
        state = get_student_skill_detail(catalog.db, user_id, skill.id)["skill"]
        return {
            key: state[key]
            for key in (
                "graded_questions_count",
                "correct_questions_count",
                "evidence_count",
                "proficiency_band",
                "confidence_score",
            )
        }

    catalog.take()
    before = evidence()

    retake = catalog.start()
    repeat = next(q for q in retake.questions if q.skill_id == skill.id)
    catalog.submit(retake, repeat.correct_answer_snapshot)

    result = get_assessment_results_data(catalog.db, user_id, retake.id)
    skill_result = next(r for r in result["skill_results"] if r["skill_id"] == skill.id)
    assert skill_result["correct_count"] == 1
    assert skill_result["evidence_questions_count"] == 0
    assert evidence() == before


def test_results_mark_repeats_and_never_relabel_the_first_attempt(catalog: Catalog):
    catalog.keep_questions("fastapi", 1)
    first, second = catalog.take(), catalog.take()

    def marked(assessment: Assessment) -> list[str]:
        result = get_assessment_results_data(
            catalog.db, assessment.user_id, assessment.id
        )
        return [r["skill_name"] for r in result["question_reviews"] if r["is_repeat"]]

    assert marked(first) == []
    assert marked(second) == ["FastAPI"]
    assert catalog.detail(first)["repeated_questions_count"] == 0


def test_blank_unseen_answers_are_not_marked_as_repeats(catalog: Catalog):
    assessment = catalog.take(answer=None)

    result = get_assessment_results_data(
        catalog.db, assessment.user_id, assessment.id
    )
    assert not any(r["is_repeat"] for r in result["question_reviews"])


def test_question_revealed_by_another_track_becomes_a_repeat(catalog: Catalog):
    """Both tracks were open when the shared common question was first chosen."""
    fastapi, django = catalog.start(), catalog.start(path="python-django")
    shared = set(_ids(fastapi)) & set(_ids(django))
    assert shared
    assert catalog.detail(fastapi)["repeated_questions_count"] == 0

    catalog.submit(django)

    assert catalog.detail(fastapi)["repeated_questions_count"] == len(shared)


# The preview shown before starting


@pytest.mark.parametrize("previous", range(QUESTIONS_PER_SKILL + 1))
@pytest.mark.parametrize("count", [6, 10, 12])
def test_preview_matches_the_assessment_that_is_created(
    catalog: Catalog, previous: int, count: int
):
    catalog.keep_questions("fastapi", 1)
    for _ in range(previous):
        catalog.take()

    preview = catalog.preview(count)
    detail = catalog.detail(catalog.start(count))

    for key in ("total_questions", "repeated_questions_count"):
        assert preview[key] == detail[key]
    covered = {q["skill_name"] for q in detail["questions"]}
    assert preview["targeted_skills_count"] == SKILLS
    assert len(preview["skills_not_covered"]) == SKILLS - len(covered)
    assert covered.isdisjoint(preview["skills_not_covered"])


def test_preview_creates_nothing(catalog: Catalog):
    catalog.student()

    catalog.preview()

    assert catalog.db.query(Assessment).count() == 0


def test_preview_reports_skills_without_any_questions(catalog: Catalog):
    catalog.keep_questions("fastapi", 0)

    assert catalog.preview(30)["skills_not_covered"] == ["FastAPI"]
    assert catalog.preview(30)["total_questions"] == 27


def test_preview_endpoint(client: TestClient, catalog: Catalog):
    params = catalog.request(12)
    assert client.get("/assessments/preview", params=params).status_code == 401

    client.post(
        "/auth/register",
        json={"name": "Asha", "email": "asha@example.com", "password": "secure-password"},
    )
    token = client.post(
        "/auth/login",
        data={"username": "asha@example.com", "password": "secure-password"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    def get(**overrides):
        return client.get(
            "/assessments/preview", params={**params, **overrides}, headers=headers
        )

    response = get()
    assert response.status_code == 200
    assert response.json() == {
        "total_questions": 12,
        "repeated_questions_count": 0,
        "targeted_skills_count": SKILLS,
        "skills_not_covered": [],
    }
    assert get(technology_path_id=9999).status_code == 422
    assert get(question_count=5).status_code == 422

    created = client.post("/assessments", json=params, headers=headers).json()
    assert created["repeated_questions_count"] == 0
    assert not any(q["is_repeat"] for q in created["questions"])


def test_questions_with_an_unknown_difficulty_are_skipped(catalog: Catalog):
    question = catalog.db.query(Question).order_by(Question.id).first()
    question.difficulty = "expert"
    catalog.db.commit()

    assessment = catalog.start(30)

    assert question.id not in _ids(assessment)
    assert assessment.total_questions == 29
