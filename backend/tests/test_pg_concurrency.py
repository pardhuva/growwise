from concurrent.futures import ThreadPoolExecutor
import threading
import uuid

import pytest

from app.db.session import SessionLocal, engine
from app.models.assessment import Assessment, SkillAssessmentResult, StudentAnswer
from app.models.catalog import CareerField, Skill, TechnologyPath
from app.models.intelligence import (
    LearningEvidence,
    LearningEvidenceQuestion,
    SkillProgressHistory,
    StudentSkillState,
)
from app.models.opportunity import Opportunity
from app.models.requirement import OpportunityRequirement
from app.models.user import User
from app.schemas.assessment import (
    AnswerSubmissionItem,
    AssessmentCreateRequest,
    AssessmentSubmitRequest,
)
from app.schemas.opportunity import OpportunityWrite
from app.schemas.requirement import RequirementWrite
from app.services.assessment_service import (
    AssessmentAlreadySubmittedError,
    AssessmentInProgressError,
    create_assessment_for_user,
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
from app.services.targeted_assessment_service import create_targeted_assessment

IS_POSTGRES = engine.dialect.name == "postgresql"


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
            assert skill_result_count == 6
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
