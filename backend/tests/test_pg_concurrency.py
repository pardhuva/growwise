from concurrent.futures import ThreadPoolExecutor
import threading
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.core.config import app_settings
from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.db.session import SessionLocal
from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    SkillAssessmentResult,
    StudentAnswer,
)
from app.models.catalog import CareerField, Skill, TechnologyPath
from app.models.intelligence import (
    LearningEvidence,
    LearningEvidenceQuestion,
    SkillProgressHistory,
    StudentSkillState,
)
from app.models.opportunity import Opportunity
from app.models.requirement import OpportunityRequirement
from app.models.suggestion import RequirementSuggestion, SuggestionRun
from app.models.user import User
from app.schemas.assessment import (
    AnswerSubmissionItem,
    AssessmentCreateRequest,
    AssessmentSubmitRequest,
    DraftAnswersRequest,
)
from app.schemas.opportunity import OpportunityWrite
from app.schemas.requirement import RequirementWrite
from app.services.assessment_service import (
    AssessmentAlreadySubmittedError,
    AssessmentInProgressError,
    create_assessment_for_user,
    save_draft_answers,
    submit_assessment_answers,
)
from app.services.opportunity_service import (
    OpportunityNotFoundError,
    create_opportunity_for_user,
    delete_opportunity_for_user,
    update_opportunity_for_user,
)
from app.services.requirement_service import (
    DuplicateRequirementError,
    add_requirement,
)
from app.services.suggestion_service import (
    SuggestionAlreadyAddedError,
    SuggestionRunInProgressError,
    accept_suggestion,
    perform_run,
    start_run,
)
from app.services.targeted_assessment_service import create_targeted_assessment
from tests.database_guard import postgres_is_approved

# These tests write to the database, so they need one that the guard approved.
IS_POSTGRES = postgres_is_approved()


@pytest.fixture(scope="module", autouse=True)
def migrated_database() -> None:
    """Bring the test database up to date. Not run when these tests are skipped."""
    # Without alembic.ini, so Alembic does not change the logging of other tests.
    config = Config()
    folder = Path(__file__).resolve().parents[1] / "alembic"
    config.set_main_option("script_location", str(folder))
    command.upgrade(config, "head")
    with SessionLocal() as db:
        seed_assessment_catalog(db)


@pytest.mark.skipif(not IS_POSTGRES, reason="Requires PostgreSQL database")
def test_postgresql_concurrent_assessment_creation_and_submission():
    """Verify PostgreSQL row locking and partial unique index prevent concurrent races."""
    test_email = f"pg_race_{uuid.uuid4().hex[:12]}@example.com"
    setup_db = SessionLocal()
    user_id = None

    try:
        user = User(
            name="PG Concurrency User",
            email=test_email,
            password_hash="not-used-in-service-test",
            is_active=True,
        )
        setup_db.add(user)
        setup_db.commit()
        setup_db.refresh(user)
        user_id = user.id

        field = (
            setup_db.query(CareerField)
            .filter(CareerField.slug == "backend-engineering")
            .first()
        )
        path = (
            setup_db.query(TechnologyPath)
            .filter(TechnologyPath.slug == "python-fastapi")
            .first()
        )
        assert field is not None and path is not None
        field_id, path_id = field.id, path.id
        setup_db.close()

        # 1. Concurrent create_assessment_for_user with force_new=False
        create_barrier = threading.Barrier(2)

        def worker_create():
            db = SessionLocal()
            try:
                create_barrier.wait(timeout=5)
                res = create_assessment_for_user(
                    db,
                    user_id,
                    AssessmentCreateRequest(
                        career_field_id=field_id,
                        technology_path_id=path_id,
                        question_count=6,
                        force_new=False,
                    ),
                )
                return ("ok", res.id)
            except AssessmentInProgressError:
                return ("conflict", None)
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            create_outcomes = list(pool.map(lambda _: worker_create(), range(2)))

        statuses = [o[0] for o in create_outcomes]
        assert sorted(statuses) == ["conflict", "ok"]
        assessment_id = next(o[1] for o in create_outcomes if o[0] == "ok")

        # Prepare answers for the created assessment
        verify_db = SessionLocal()
        assessment = (
            verify_db.query(Assessment).filter(Assessment.id == assessment_id).first()
        )
        assert assessment is not None
        answers = [
            AnswerSubmissionItem(
                assessment_question_id=q.id,
                submitted_answer=q.correct_answer_snapshot,
            )
            for q in assessment.questions
        ]
        verify_db.close()

        # 2. Concurrent submit_assessment_answers on the same assessment
        submit_barrier = threading.Barrier(2)

        def worker_submit():
            db = SessionLocal()
            try:
                submit_barrier.wait(timeout=5)
                submit_assessment_answers(
                    db,
                    user_id,
                    assessment_id,
                    AssessmentSubmitRequest(answers=answers),
                )
                return "ok"
            except AssessmentAlreadySubmittedError:
                return "conflict"
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            submit_outcomes = list(pool.map(lambda _: worker_submit(), range(2)))

        assert sorted(submit_outcomes) == ["conflict", "ok"]

        # Verify no duplicate answers or skill results exist in PostgreSQL
        check_db = SessionLocal()
        try:
            answer_count = (
                check_db.query(StudentAnswer)
                .filter(StudentAnswer.assessment_id == assessment_id)
                .count()
            )
            skill_result_count = (
                check_db.query(SkillAssessmentResult)
                .filter(SkillAssessmentResult.assessment_id == assessment_id)
                .count()
            )
            submitted_assessment = (
                check_db.query(Assessment)
                .filter(Assessment.id == assessment_id)
                .first()
            )
            assert submitted_assessment.status == "submitted"
            assert submitted_assessment.score_percentage == 100.0
            assert answer_count == 6
            # Six questions are three each for two skills.
            assert skill_result_count == 2
        finally:
            check_db.close()
    finally:
        cleanup_db = SessionLocal()
        try:
            if user_id is not None:
                cleanup_db.query(SkillProgressHistory).filter(
                    SkillProgressHistory.user_id == user_id
                ).delete()
                cleanup_db.query(LearningEvidenceQuestion).filter(
                    LearningEvidenceQuestion.user_id == user_id
                ).delete()
                cleanup_db.query(LearningEvidence).filter(
                    LearningEvidence.user_id == user_id
                ).delete()
                cleanup_db.query(StudentSkillState).filter(
                    StudentSkillState.user_id == user_id
                ).delete()
                user_assessments = (
                    cleanup_db.query(Assessment)
                    .filter(Assessment.user_id == user_id)
                    .all()
                )
                for a in user_assessments:
                    cleanup_db.delete(a)
                ephemeral_user = (
                    cleanup_db.query(User).filter(User.id == user_id).first()
                )
                if ephemeral_user is not None:
                    cleanup_db.delete(ephemeral_user)
                cleanup_db.commit()
        finally:
            cleanup_db.close()


@pytest.mark.skipif(not IS_POSTGRES, reason="Requires PostgreSQL database")
def test_postgresql_concurrent_tracks_count_shared_questions_once():
    """Two tracks share common questions; submitting both at once must not double count."""
    setup_db = SessionLocal()
    user = User(
        name="PG Shared Questions",
        email=f"pg_shared_{uuid.uuid4().hex[:12]}@example.com",
        is_active=True,
    )
    setup_db.add(user)
    setup_db.commit()
    user_id = user.id

    try:
        submissions = []
        question_ids = []
        for slug in ("python-fastapi", "python-django"):
            path = setup_db.query(TechnologyPath).filter_by(slug=slug).one()
            assessment = create_assessment_for_user(
                setup_db,
                user_id,
                AssessmentCreateRequest(
                    career_field_id=path.career_field_id,
                    technology_path_id=path.id,
                    question_count=10,
                ),
            )
            question_ids.append({q.question_id for q in assessment.questions})
            submissions.append(
                (
                    assessment.id,
                    [
                        AnswerSubmissionItem(
                            assessment_question_id=q.id,
                            submitted_answer=q.correct_answer_snapshot,
                        )
                        for q in assessment.questions
                    ],
                )
            )
        assert question_ids[0] & question_ids[1]
        setup_db.close()

        barrier = threading.Barrier(2)

        def submit(submission):
            assessment_id, answers = submission
            db = SessionLocal()
            try:
                barrier.wait(timeout=5)
                submit_assessment_answers(
                    db, user_id, assessment_id, AssessmentSubmitRequest(answers=answers)
                )
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(submit, submissions))

        check_db = SessionLocal()
        try:
            counted = [
                row.question_id
                for row in check_db.query(LearningEvidenceQuestion).filter_by(
                    user_id=user_id, counts_as_evidence=True
                )
            ]
            assert sorted(counted) == sorted(question_ids[0] | question_ids[1])
            states = check_db.query(StudentSkillState).filter_by(user_id=user_id).all()
            assert sum(s.graded_questions_count for s in states) == len(counted)
        finally:
            check_db.close()
    finally:
        cleanup_db = SessionLocal()
        try:
            for model in (
                LearningEvidenceQuestion,
                SkillProgressHistory,
                LearningEvidence,
                StudentSkillState,
            ):
                cleanup_db.query(model).filter_by(user_id=user_id).delete()
            for assessment in cleanup_db.query(Assessment).filter_by(user_id=user_id):
                cleanup_db.delete(assessment)
            cleanup_db.flush()
            cleanup_db.query(User).filter_by(id=user_id).delete()
            cleanup_db.commit()
        finally:
            cleanup_db.close()


@pytest.mark.skipif(not IS_POSTGRES, reason="Requires PostgreSQL database")
def test_postgresql_editing_while_deleting_an_opportunity_never_crashes():
    """The edit either succeeds first or reports the opportunity as missing."""
    data = OpportunityWrite(title="T", company_name="C", job_description="D")
    setup_db = SessionLocal()
    user = User(
        name="PG Opportunity User",
        email=f"pg_opportunity_{uuid.uuid4().hex[:12]}@example.com",
        password_hash="not-used-in-service-test",
        is_active=True,
    )
    setup_db.add(user)
    setup_db.commit()
    user_id = user.id

    def run(action, barrier, *args):
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            action(db, user_id, *args)
            return "ok"
        except OpportunityNotFoundError:
            return "missing"
        finally:
            db.close()

    try:
        for _ in range(40):
            target = create_opportunity_for_user(setup_db, user_id, data).id
            barrier = threading.Barrier(2)
            with ThreadPoolExecutor(max_workers=2) as pool:
                edit = pool.submit(
                    run, update_opportunity_for_user, barrier, target, data
                )
                delete = pool.submit(
                    run, delete_opportunity_for_user, barrier, target
                )
                assert edit.result(timeout=20) in {"ok", "missing"}
                assert delete.result(timeout=20) == "ok"

        assert setup_db.query(Opportunity).filter_by(user_id=user_id).count() == 0
    finally:
        setup_db.rollback()
        setup_db.query(Opportunity).filter_by(user_id=user_id).delete()
        setup_db.query(User).filter_by(id=user_id).delete()
        setup_db.commit()
        setup_db.close()


@pytest.mark.skipif(not IS_POSTGRES, reason="Requires PostgreSQL database")
def test_postgresql_simultaneous_changes_to_one_job_stay_consistent():
    """Double clicks create one requirement and one assessment, never two.

    Deleting the job at the same moment either wins or leaves the assessment
    without a job. It never crashes or deadlocks.
    """
    data = OpportunityWrite(title="T", company_name="C", job_description="D")
    setup_db = SessionLocal()
    user = User(
        name="PG Target User",
        email=f"pg_target_{uuid.uuid4().hex[:12]}@example.com",
        password_hash="not-used-in-service-test",
        is_active=True,
    )
    setup_db.add(user)
    setup_db.commit()
    user_id = user.id
    skill_id = setup_db.query(Skill.id).filter_by(slug="python").scalar()
    requirement = RequirementWrite(text="Python", skill_ids=[skill_id])

    def race(*actions) -> list[str]:
        barrier = threading.Barrier(len(actions))

        def run(action):
            db = SessionLocal()
            try:
                barrier.wait(timeout=10)
                action(db)
                return "ok"
            except (DuplicateRequirementError, AssessmentInProgressError):
                return "duplicate"
            except OpportunityNotFoundError:
                return "missing"
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            return [f.result(timeout=20) for f in [pool.submit(run, a) for a in actions]]

    try:
        for _ in range(20):
            target = create_opportunity_for_user(setup_db, user_id, data).id

            def add(db, target=target):
                add_requirement(db, user_id, target, requirement)

            def start(db, target=target):
                create_targeted_assessment(db, user_id, target)

            def delete(db, target=target):
                delete_opportunity_for_user(db, user_id, target)

            assert sorted(race(add, add)) == ["duplicate", "ok"]
            assert sorted(race(start, start)) == ["duplicate", "ok"]
            setup_db.rollback()
            assert (
                setup_db.query(OpportunityRequirement)
                .filter_by(opportunity_id=target)
                .count()
                == 1
            )
            assert (
                setup_db.query(Assessment).filter_by(opportunity_id=target).count() == 1
            )
            setup_db.rollback()

            outcome = race(
                lambda db, target=target: create_targeted_assessment(
                    db, user_id, target, force_new=True
                ),
                delete,
            )
            assert outcome in (["ok", "ok"], ["missing", "ok"])
        setup_db.rollback()
        assert setup_db.query(Assessment).filter_by(user_id=user_id).count() >= 20
    finally:
        setup_db.rollback()
        for assessment in setup_db.query(Assessment).filter_by(user_id=user_id):
            setup_db.delete(assessment)
        for opportunity in setup_db.query(Opportunity).filter_by(user_id=user_id):
            setup_db.delete(opportunity)
        setup_db.flush()
        setup_db.query(User).filter_by(id=user_id).delete()
        setup_db.commit()
        setup_db.close()


@pytest.mark.skipif(not IS_POSTGRES, reason="Requires PostgreSQL database")
def test_postgresql_simultaneous_suggestion_requests_stay_consistent(monkeypatch):
    """One search at a time, one requirement per suggestion, and no deadlocks."""
    monkeypatch.setattr(app_settings, "REQUIREMENT_SUGGESTIONS", "rules")
    setup_db = SessionLocal()
    user = User(
        name="PG Suggestions User",
        email=f"pg_suggest_{uuid.uuid4().hex[:12]}@example.com",
        password_hash="not-used-in-service-test",
        is_active=True,
    )
    setup_db.add(user)
    setup_db.commit()
    user_id = user.id
    data = OpportunityWrite(
        title="Engineer",
        company_name="Acme",
        job_description="Requirements:\n- Java",
    )

    def race(*actions) -> list[str]:
        barrier = threading.Barrier(len(actions))

        def attempt(action) -> str:
            with SessionLocal() as db:
                barrier.wait()
                try:
                    action(db)
                    return "ok"
                except (SuggestionRunInProgressError, SuggestionAlreadyAddedError):
                    return "refused"
                except OpportunityNotFoundError:
                    return "missing"

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            futures = [pool.submit(attempt, action) for action in actions]
            return [future.result(timeout=20) for future in futures]

    try:
        for _ in range(15):
            jobs = [create_opportunity_for_user(setup_db, user_id, data).id for _ in "ab"]
            runs = []

            def start(job):
                def action(db):
                    runs.append(start_run(db, user_id, job, lambda _key: None)["id"])

                return action

            # Two jobs, so only the lock on the student can prevent this.
            assert sorted(race(*map(start, jobs))) == ["ok", "refused"]
            setup_db.rollback()
            job = setup_db.get(SuggestionRun, runs[0]).opportunity_id
            setup_db.rollback()
            perform_run(runs[0], SessionLocal, llm=None)
            (suggestion,) = setup_db.query(RequirementSuggestion).filter_by(
                run_id=runs[0]
            )
            suggestion_id = suggestion.id
            setup_db.rollback()

            def accept(db, job=job, suggestion_id=suggestion_id):
                accept_suggestion(
                    db, user_id, job, suggestion_id, RequirementWrite(text="Java")
                )

            def assess(db, job=job):
                create_targeted_assessment(db, user_id, job, force_new=True)

            def delete(db, job=job):
                delete_opportunity_for_user(db, user_id, job)

            assert sorted(race(accept, accept)) == ["ok", "refused"]
            assert race(start(job), assess) == ["ok", "ok"]
            # The job is deleted while its search is finishing.
            assert race(delete, lambda _db, r=runs[-1]: perform_run(r, SessionLocal, None)) == [
                "ok",
                "ok",
            ]
            setup_db.rollback()
            assert setup_db.query(SuggestionRun).filter_by(opportunity_id=job).count() == 0
            setup_db.rollback()
    finally:
        setup_db.rollback()
        for job_id in [
            row.id for row in setup_db.query(Opportunity.id).filter_by(user_id=user_id)
        ]:
            delete_opportunity_for_user(setup_db, user_id, job_id)
        for assessment in setup_db.query(Assessment).filter_by(user_id=user_id):
            setup_db.delete(assessment)
        setup_db.flush()
        setup_db.query(User).filter_by(id=user_id).delete()
        setup_db.commit()
        setup_db.close()


@pytest.mark.skipif(not IS_POSTGRES, reason="Requires PostgreSQL database")
def test_postgresql_saving_answers_while_submitting_takes_turns():
    """A save is kept before submission or refused after it, never left behind."""
    db = SessionLocal()
    user = User(
        name="PG Draft User",
        email=f"pg_draft_{uuid.uuid4().hex[:12]}@example.com",
        password_hash="not-used-in-service-test",
        is_active=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    selection = AssessmentCreateRequest(
        career_field_id=db.query(CareerField.id)
        .filter_by(slug="backend-engineering")
        .scalar(),
        technology_path_id=db.query(TechnologyPath.id)
        .filter_by(slug="python-fastapi")
        .scalar(),
        question_count=6,
    )

    try:
        for _ in range(10):
            assessment = create_assessment_for_user(db, user_id, selection)
            assessment_id = assessment.id
            answers = [
                AnswerSubmissionItem(
                    assessment_question_id=question.id, submitted_answer="A"
                )
                for question in assessment.questions
            ]
            db.commit()
            barrier = threading.Barrier(3)

            def run(
                action,
                payload,
                barrier=barrier,
                assessment_id=assessment_id,
            ) -> str:
                session = SessionLocal()
                try:
                    barrier.wait(timeout=10)
                    action(session, user_id, assessment_id, payload)
                    return "ok"
                except AssessmentAlreadySubmittedError:
                    return "closed"
                finally:
                    session.close()

            draft = DraftAnswersRequest(answers=answers)
            with ThreadPoolExecutor(max_workers=3) as pool:
                saves = [pool.submit(run, save_draft_answers, draft) for _ in range(2)]
                submission = pool.submit(
                    run, submit_assessment_answers, AssessmentSubmitRequest(answers=answers)
                )
                assert submission.result(timeout=20) == "ok"
                for save in saves:
                    assert save.result(timeout=20) in ("ok", "closed")

            leftovers = (
                db.query(AssessmentQuestion)
                .filter_by(assessment_id=assessment_id)
                .filter(AssessmentQuestion.draft_answer.isnot(None))
                .count()
            )
            assert leftovers == 0
            db.commit()
    finally:
        db.rollback()
        for model in (
            LearningEvidenceQuestion,
            LearningEvidence,
            SkillProgressHistory,
            StudentSkillState,
        ):
            db.query(model).filter_by(user_id=user_id).delete()
        for assessment in db.query(Assessment).filter_by(user_id=user_id):
            db.delete(assessment)
        db.flush()
        db.query(User).filter_by(id=user_id).delete()
        db.commit()
        db.close()
