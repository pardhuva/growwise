"""Rules deciding which answers count as proficiency evidence.

1. Repeated questions are graded and shown, but add no proficiency or confidence.
2. Blank answers lower the assessment score, but are not proficiency evidence.
3. A proficiency band needs 3 distinct answered questions, and is provisional there.

Attempts are built directly so these tests do not depend on question selection.
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.services.assessment_service as assessment_service
from app.models.assessment import Assessment, AssessmentQuestion, StudentAnswer
from app.models.catalog import CareerField, Question, Skill, TechnologyPath, Topic
from app.models.intelligence import LearningEvidence, LearningEvidenceQuestion
from app.models.user import User
from app.schemas.assessment import AnswerSubmissionItem, AssessmentSubmitRequest
from app.services.intelligence_service import (
    AnsweredQuestion,
    get_revision_recommendations,
    get_student_skill_detail,
    record_learning_evidence,
)

RIGHT, WRONG, BLANK = "right", "wrong", None


class World:
    """One skill with as many questions as a test needs, plus attempt helpers."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.field = CareerField(slug="field", name="Field")
        self.skill = Skill(slug="skill", name="Skill")
        db.add_all([self.field, self.skill])
        db.flush()
        self.path = TechnologyPath(
            career_field_id=self.field.id, slug="path", name="Path"
        )
        self.topic = Topic(skill_id=self.skill.id, slug="topic", name="Topic")
        db.add_all([self.path, self.topic])
        db.flush()
        self.student = self.add_student("student")

    def add_student(self, name: str) -> User:
        user = User(name=name, email=f"{name}@example.com")
        self.db.add(user)
        self.db.flush()
        return user

    def questions(self, count: int, difficulty: str = "intermediate") -> list[Question]:
        rows = [
            Question(
                skill_id=self.skill.id,
                topic_id=self.topic.id,
                question_type="objective",
                difficulty=difficulty,
                prompt=f"{difficulty} question {i}",
                correct_answer=RIGHT,
            )
            for i in range(count)
        ]
        self.db.add_all(rows)
        self.db.flush()
        return rows

    def start(
        self,
        questions: list[Question],
        *,
        student: User | None = None,
        status: str = "in_progress",
    ) -> Assessment:
        assessment = Assessment(
            user_id=(student or self.student).id,
            career_field_id=self.field.id,
            technology_path_id=self.path.id,
            experience_level="beginner",
            status=status,
            total_questions=len(questions),
        )
        self.db.add(assessment)
        self.db.flush()
        self.db.add_all(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_id=q.id,
                skill_id=q.skill_id,
                topic_id=q.topic_id,
                skill_scope="common",
                order_index=index,
                question_type=q.question_type,
                difficulty=q.difficulty,
                prompt_snapshot=q.prompt,
                correct_answer_snapshot=q.correct_answer,
            )
            for index, q in enumerate(questions, start=1)
        )
        self.db.commit()
        return assessment

    def attempt(
        self,
        answers: list[tuple[Question, str | None]],
        *,
        student: User | None = None,
    ) -> Assessment:
        """Submit one assessment answering each question as given."""
        student = student or self.student
        assessment = self.start([q for q, _ in answers], student=student)
        answer_by_question = {q.id: answer for q, answer in answers}
        payload = AssessmentSubmitRequest(
            answers=[
                AnswerSubmissionItem(
                    assessment_question_id=aq.id,
                    submitted_answer=answer_by_question[aq.question_id],
                )
                for aq in assessment.questions
            ]
        )
        return assessment_service.submit_assessment_answers(
            self.db, student.id, assessment.id, payload
        )

    def practise(
        self, source_id: int, answers: list[tuple[Question, str | None]], **kwargs
    ) -> None:
        """Record answers the way a future tutor or practice feature will."""
        outcomes = {RIGHT: True, WRONG: False, BLANK: None}
        record_learning_evidence(
            self.db,
            user_id=self.student.id,
            skill_id=self.skill.id,
            topic_id=self.topic.id,
            source_type="practice_quiz",
            source_id=source_id,
            answers=[AnsweredQuestion(q.id, outcomes[a]) for q, a in answers],
            **kwargs,
        )
        self.db.commit()

    def results(self, assessment: Assessment) -> dict:
        """Return the assessment results the API serves."""
        return assessment_service.get_assessment_results_data(
            self.db, assessment.user_id, assessment.id
        )

    def state(
        self, *, student: User | None = None, now: datetime | None = None
    ) -> dict:
        """Return the skill snapshot the API serves."""
        return get_student_skill_detail(
            self.db, (student or self.student).id, self.skill.id, now=now
        )["skill"]


@pytest.fixture()
def world(db_session: Session) -> World:
    return World(db_session)


def _all(questions: list[Question], answer: str | None) -> list[tuple]:
    return [(q, answer) for q in questions]


def _evidence(state: dict) -> tuple:
    return (
        state["proficiency_score"],
        state["confidence_score"],
        state["graded_questions_count"],
    )


# Rule 1: repeated questions


def test_repeating_questions_does_not_change_proficiency_or_confidence(world: World):
    questions = world.questions(3)
    world.attempt(_all(questions, WRONG))
    before = _evidence(world.state())

    world.attempt(_all(questions, RIGHT))
    world.attempt(_all(questions, RIGHT))

    assert _evidence(world.state()) == before


def test_repeated_questions_are_still_graded(world: World):
    questions = world.questions(3)
    world.attempt(_all(questions, WRONG))

    retake = world.attempt(_all(questions, RIGHT))

    assert retake.score_percentage == 100.0
    assert retake.correct_count == 3


def test_only_unseen_questions_count_in_a_mixed_attempt(world: World):
    seen, new = world.questions(3), world.questions(1, "advanced")
    world.attempt(_all(seen, RIGHT))

    world.attempt(_all(seen, WRONG) + _all(new, RIGHT))

    state = world.state()
    assert state["graded_questions_count"] == 4
    assert state["proficiency_score"] == 100.0


def test_repeating_questions_does_not_refresh_stale_evidence(
    world: World, monkeypatch: pytest.MonkeyPatch
):
    """Freshness feeds confidence, so a refresh would be confidence from a repeat."""
    today = datetime.now(timezone.utc)
    questions = world.questions(3)

    class LongAgo(datetime):
        @classmethod
        def now(cls, tz=None):
            return today - timedelta(days=45)

    with monkeypatch.context() as patch:
        patch.setattr(assessment_service, "datetime", LongAgo)
        world.attempt(_all(questions, RIGHT))
    assert world.state(now=today)["freshness_status"] == "stale"

    world.attempt(_all(questions, RIGHT))

    assert world.state()["freshness_status"] == "stale"


def test_question_left_blank_then_repeated_is_not_evidence(world: World):
    """Submitting reveals the answer key even for questions left blank."""
    questions = world.questions(3)
    world.attempt(_all(questions, BLANK))

    world.attempt(_all(questions, RIGHT))

    assert world.state()["proficiency_band"] == "untested"


def test_question_from_abandoned_attempt_still_counts(world: World):
    """Abandoned attempts never reveal the answer key."""
    questions = world.questions(3)
    world.start(questions, status="abandoned")

    world.attempt(_all(questions, RIGHT))

    assert world.state()["graded_questions_count"] == 3


def test_repeats_are_tracked_per_student(world: World):
    questions = world.questions(3)
    world.attempt(_all(questions, RIGHT))
    other = world.add_student("other")

    world.attempt(_all(questions, RIGHT), student=other)

    assert world.state(student=other)["graded_questions_count"] == 3


# Rule 2: blank answers


def test_blank_answers_count_as_incorrect_in_the_assessment_score(world: World):
    questions = world.questions(4)

    result = world.attempt(_all(questions[:3], RIGHT) + _all(questions[3:], BLANK))

    assert result.score_percentage == 75.0


@pytest.mark.parametrize("blank", [None, "", "   "])
def test_fully_blank_attempt_leaves_skill_untested(world: World, blank: str | None):
    world.attempt(_all(world.questions(3), blank))

    state = world.state()
    assert state["proficiency_band"] == "untested"
    assert state["proficiency_score"] is None
    assert state["confidence_score"] == 0.0


def test_blank_answers_are_left_out_of_a_partly_answered_attempt(world: World):
    questions = world.questions(6)

    world.attempt(_all(questions[:3], RIGHT) + _all(questions[3:], BLANK))

    state = world.state()
    assert state["proficiency_score"] == 100.0
    assert state["graded_questions_count"] == 3


def test_blank_attempt_does_not_change_existing_proficiency(world: World):
    world.attempt(_all(world.questions(3), RIGHT))
    before = _evidence(world.state())

    world.attempt(_all(world.questions(3, "advanced"), BLANK))

    assert _evidence(world.state()) == before


# Rule 3: minimum evidence and confidence


@pytest.mark.parametrize("count", [1, 2])
@pytest.mark.parametrize("answer", [RIGHT, WRONG])
def test_fewer_than_three_questions_is_insufficient_evidence(
    world: World, count: int, answer: str
):
    world.attempt(_all(world.questions(count), answer))

    assert world.state()["proficiency_band"] == "insufficient_evidence"


def test_repeats_do_not_count_towards_the_minimum(world: World):
    questions = world.questions(2)
    world.attempt(_all(questions, RIGHT))
    world.attempt(_all(questions, RIGHT))

    assert world.state()["proficiency_band"] == "insufficient_evidence"


def test_three_questions_give_a_provisional_band_only(world: World):
    world.attempt(_all(world.questions(3), RIGHT))

    state = world.state()
    assert state["proficiency_band"] not in {"untested", "insufficient_evidence"}
    assert state["proficiency_band"] != "strong"
    assert state["confidence_level"] != "high"


def test_broad_independent_evidence_can_reach_strong_and_high_confidence(world: World):
    """Guards against rules so strict that mastery can never be shown."""
    for difficulty in ("beginner", "intermediate", "advanced"):
        world.attempt(_all(world.questions(4, difficulty), RIGHT))

    state = world.state()
    assert state["proficiency_band"] == "strong"
    assert state["confidence_level"] == "high"


def test_harder_questions_give_more_confidence_than_easy_ones(world: World):
    other = world.add_student("other")
    world.attempt(_all(world.questions(3, "beginner"), RIGHT))
    world.attempt(_all(world.questions(3, "advanced"), RIGHT), student=other)

    easy, hard = world.state(), world.state(student=other)
    assert hard["confidence_score"] > easy["confidence_score"]


def test_separate_attempts_give_more_confidence_than_one(world: World):
    other = world.add_student("other")
    questions = world.questions(6)
    world.attempt(_all(questions, RIGHT))
    world.attempt(_all(questions[:3], RIGHT), student=other)
    world.attempt(_all(questions[3:], RIGHT), student=other)

    one, two = world.state(), world.state(student=other)
    assert two["confidence_score"] > one["confidence_score"]


# History must survive


def test_retake_leaves_earlier_answers_and_evidence_untouched(world: World):
    def snapshot(model, ids: set[int] | None = None) -> dict[int, tuple]:
        world.db.expire_all()
        columns = [column.key for column in model.__table__.columns]
        return {
            row.id: tuple(str(getattr(row, column)) for column in columns)
            for row in world.db.query(model).all()
            if ids is None or row.id in ids
        }

    questions = world.questions(3)
    world.attempt(_all(questions, WRONG))
    models = (Assessment, AssessmentQuestion, StudentAnswer, LearningEvidence)
    before = {model: snapshot(model) for model in models}

    world.attempt(_all(questions, RIGHT))

    for model in models:
        assert before[model]
        assert snapshot(model, set(before[model])) == before[model]


# Evidence from sources other than assessments


def test_practising_the_same_questions_repeatedly_counts_once(world: World):
    questions = world.questions(3)
    world.practise(1, _all(questions, WRONG))
    before = _evidence(world.state())

    for source_id in range(2, 6):
        world.practise(source_id, _all(questions, RIGHT))

    assert _evidence(world.state()) == before


def test_repeats_are_detected_across_assessments_and_practice(world: World):
    assessed, practised = world.questions(3), world.questions(3, "advanced")
    world.attempt(_all(assessed, RIGHT))
    world.practise(1, _all(practised, RIGHT))
    before = _evidence(world.state())
    assert before[2] == 6

    world.practise(2, _all(assessed, WRONG))
    world.attempt(_all(practised, WRONG))

    assert _evidence(world.state()) == before


def test_blank_practice_answers_are_not_evidence(world: World):
    questions = world.questions(3)

    world.practise(1, _all(questions, BLANK))
    world.practise(2, _all(questions, RIGHT))

    assert world.state()["proficiency_band"] == "untested"


def test_untrusted_grading_is_logged_but_not_counted(world: World):
    questions = world.questions(3)

    world.practise(1, _all(questions, RIGHT), affects_proficiency=False)

    assert world.state()["proficiency_band"] == "untested"
    assert world.db.query(LearningEvidenceQuestion).count() == 3


def test_database_rejects_counting_a_question_twice(world: World):
    """The guarantee must hold even if application code gets it wrong."""
    question = world.questions(1)[0]
    world.practise(1, [(question, RIGHT)])
    world.practise(2, [(question, RIGHT)])
    repeat = (
        world.db.query(LearningEvidenceQuestion)
        .filter_by(question_id=question.id, counts_as_evidence=False)
        .one()
    )

    repeat.counts_as_evidence = True

    with pytest.raises(IntegrityError):
        world.db.flush()
    world.db.rollback()


# The same rules on every screen


def test_results_hide_percentage_below_the_minimum(world: World):
    result = world.results(world.attempt(_all(world.questions(1), RIGHT)))

    skill = result["skill_results"][0]
    assert (skill["correct_count"], skill["total_questions"]) == (1, 1)
    assert skill["score_percentage"] is None
    assert skill["proficiency_band"] == "insufficient_evidence"
    report = result["skill_gap_report"]
    assert report["insufficient_evidence_skills"] == ["Skill"]
    assert report["strong_skills"] == report["gap_skills"] == []


def test_profile_hides_percentage_below_the_minimum_but_keeps_the_count(world: World):
    world.attempt(_all(world.questions(1), RIGHT))

    state = world.state()
    assert state["proficiency_score"] is None
    assert state["correct_questions_count"] == state["graded_questions_count"] == 1


def test_results_of_a_pure_retake_show_no_new_evidence(world: World):
    questions = world.questions(3)
    first = world.attempt(_all(questions, WRONG))
    retake = world.attempt(_all(questions, RIGHT))

    result = world.results(retake)
    assert result["assessment"]["score_percentage"] == 100.0
    assert result["skill_results"][0]["evidence_questions_count"] == 0
    assert result["skill_results"][0]["proficiency_band"] == "insufficient_evidence"
    # Looking back at the first attempt still shows what it showed originally.
    first_skill = world.results(first)["skill_results"][0]
    assert first_skill["proficiency_band"] == "needs_improvement"
    assert first_skill["is_gap"] is True


def test_results_and_profile_agree_after_one_attempt(world: World):
    questions = world.questions(5)
    result = world.results(
        world.attempt(_all(questions[:4], RIGHT) + _all(questions[4:], BLANK))
    )

    skill, state = result["skill_results"][0], world.state()
    for key in ("proficiency_band", "is_provisional"):
        assert skill[key] == state[key]
    assert skill["evidence_questions_count"] == state["graded_questions_count"] == 4
    assert skill["evidence_correct_count"] == state["correct_questions_count"] == 4
    assert skill["score_percentage"] == state["proficiency_score"] == 100.0


def test_result_percentage_never_contradicts_its_band(world: World):
    """Blanks lower the attempt score, not the percentage shown beside the band."""
    questions = world.questions(6)

    assessment = world.attempt(
        _all(questions[:3], RIGHT) + _all(questions[3:], BLANK)
    )

    result = world.results(assessment)
    skill = result["skill_results"][0]
    assert result["assessment"]["score_percentage"] == 50.0
    assert (skill["correct_count"], skill["total_questions"]) == (3, 6)
    assert skill["score_percentage"] == 100.0
    assert skill["proficiency_band"] == "moderate"


# Repeated mistakes as revision hints


def test_repeated_mistake_is_a_revision_hint_without_changing_proficiency(world: World):
    questions = world.questions(3)
    first = _all(questions[:2], RIGHT) + _all(questions[2:], WRONG)
    world.attempt(first)
    before = _evidence(world.state())

    world.attempt(first)

    assert _evidence(world.state()) == before
    topic = get_student_skill_detail(world.db, world.student.id, world.skill.id)[
        "topic_evidence"
    ][0]
    assert topic["repeated_mistakes"] is True
    assert topic["questions_total"] == 3
    recommendation = get_revision_recommendations(world.db, world.student.id)[0]
    assert recommendation["focus_topics"] == ["Topic"]


def test_repeating_a_question_correctly_does_not_clear_its_revision_hint(world: World):
    questions = world.questions(3)
    world.attempt(_all(questions, WRONG))

    world.attempt(_all(questions, RIGHT))

    assert world.state()["weak_topics"] == ["Topic"]
