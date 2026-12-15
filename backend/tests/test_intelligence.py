from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.services.assessment_service as assessment_service_module
import app.services.intelligence_service as intelligence_service_module
from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    SkillAssessmentResult,
    StudentAnswer,
)
from app.models.catalog import CareerField, Question, Skill, TechnologyPath, Topic
from app.models.intelligence import (
    LearningEvidence,
    LearningEvidenceQuestion,
    SkillProgressHistory,
    StudentSkillState,
)
from app.models.student_profile import StudentProfile
from app.services.intelligence_service import (
    AnsweredQuestion,
    InvalidEvidenceError,
    backfill_intelligence_from_assessments,
    compute_confidence,
    compute_freshness_status,
    record_assessment_intelligence,
    record_learning_evidence,
)


def _register_and_login(
    client: TestClient,
    *,
    name: str,
    email: str,
) -> dict[str, str]:
    reg = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/auth/login",
        data={"username": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _get_backend_fastapi_ids(db_session: Session) -> tuple[int, int]:
    field = (
        db_session.query(CareerField)
        .filter(CareerField.slug == "backend-engineering")
        .first()
    )
    path = (
        db_session.query(TechnologyPath)
        .filter(TechnologyPath.slug == "python-fastapi")
        .first()
    )
    assert field is not None and path is not None
    return field.id, path.id


def _answers(
    db: Session,
    skill: Skill,
    topic: Topic | None = None,
    *,
    right: int = 0,
    wrong: int = 0,
) -> list[AnsweredQuestion]:
    """Create new advanced questions for a skill and return answers to them."""
    topic = topic or db.query(Topic).filter(Topic.skill_id == skill.id).first()
    answers = []
    for is_correct in [True] * right + [False] * wrong:
        question = Question(
            skill_id=skill.id,
            topic_id=topic.id,
            question_type="objective",
            difficulty="advanced",
            prompt="Test question",
            correct_answer="right",
        )
        db.add(question)
        db.flush()
        answers.append(AnsweredQuestion(question.id, is_correct))
    return answers


def test_intelligence_endpoints_require_auth(client: TestClient):
    assert client.get("/intelligence/skills").status_code == 401
    assert client.get("/intelligence/skills/1").status_code == 401
    assert client.get("/intelligence/progress").status_code == 401
    assert client.get("/intelligence/revision-recommendations").status_code == 401


def test_assessment_submission_populates_intelligence_and_untested_skills(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers_a = _register_and_login(client, name="Asha", email="asha@example.com")
    headers_b = _register_and_login(client, name="Ravi", email="ravi@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    # Save profile track so untested skills are included in intelligence overview
    assert (
        client.post(
            "/profiles/me",
            headers=headers_a,
            json={
                "career_field_id": field_id,
                "technology_path_id": path_id,
                "experience_level": "Beginner",
            },
        ).status_code
        == 201
    )

    # Start 6-question assessment (covers 6 of 10 track skills -> 4 untested)
    start_res = client.post(
        "/assessments",
        headers=headers_a,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    ).json()

    aqs = {
        row.id: row
        for row in db_session.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == start_res["id"])
        .all()
    }

    answers = [
        {
            "assessment_question_id": q["id"],
            "submitted_answer": (
                aqs[q["id"]].correct_answer_snapshot
                if q["skill_scope"] == "common"
                else "WRONG"
            ),
        }
        for q in start_res["questions"]
    ]
    submit_res = client.post(
        f"/assessments/{start_res['id']}/submit",
        headers=headers_a,
        json={"answers": answers},
    )
    assert submit_res.status_code == 200

    skills_res = client.get("/intelligence/skills", headers=headers_a)
    assert skills_res.status_code == 200
    overview = skills_res.json()
    assert overview["summary"]["total_skills"] == 10
    assert overview["summary"]["strong_count"] == 0
    assert overview["summary"]["needs_improvement_count"] == 0
    assert overview["summary"]["insufficient_evidence_count"] == 6
    assert overview["summary"]["untested_count"] == 4

    # Cross-user isolation: User B has no assessed skills and no shared evidence
    b_overview = client.get("/intelligence/skills", headers=headers_b).json()
    assert b_overview["summary"]["total_skills"] == 0
    b_progress = client.get("/intelligence/progress", headers=headers_b).json()
    assert b_progress["history"] == []

    # Check single-session confidence cap (1 question -> low confidence <= 0.65)
    assessed_skill = next(
        s
        for s in overview["skills"]
        if s["graded_questions_count"] == 1 and s["correct_questions_count"] == 0
    )
    assert assessed_skill["proficiency_band"] == "insufficient_evidence"
    assert assessed_skill["proficiency_score"] is None
    assert assessed_skill["confidence_score"] <= 0.65
    assert assessed_skill["freshness_status"] == "fresh"

    detail_res = client.get(
        f"/intelligence/skills/{assessed_skill['skill_id']}",
        headers=headers_a,
    )
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["topic_evidence"]) == 1
    assert detail["topic_evidence"][0]["needs_revision"] is True
    assert len(detail["progress_history"]) == 1

    # Progress history endpoint
    prog_res = client.get("/intelligence/progress", headers=headers_a)
    assert prog_res.status_code == 200
    assert len(prog_res.json()["history"]) == 6

    # Skills with a known mistake come before the other unverified skills
    recs = client.get(
        "/intelligence/revision-recommendations",
        headers=headers_a,
    ).json()
    assert len(recs) == 10  # 6 insufficient evidence + 4 untested
    assert all(r["proficiency_band"] == "insufficient_evidence" for r in recs[:3])
    assert all(r["focus_topics"] for r in recs[:3])
    assert "0 of 1 correct" in recs[0]["reason"]
    assert not any(r["focus_topics"] for r in recs[3:])


def test_lesson_completed_does_not_increase_proficiency_and_recency_weighting_evolves(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Meera", email="meera@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]

    skill = db_session.query(Skill).filter(Skill.slug == "database-fundamentals").first()
    topic = db_session.query(Topic).filter(Topic.skill_id == skill.id).first()

    t0 = datetime.now(timezone.utc) - timedelta(days=5)
    t1 = datetime.now(timezone.utc) - timedelta(days=3)
    t2 = datetime.now(timezone.utc) - timedelta(days=1)

    # 1. Completing a lesson records activity ONLY — proficiency stays untested
    state_after_lesson = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="lesson_completed",
        source_id=101,
        recorded_at=t0,
    )
    db_session.commit()
    assert state_after_lesson.proficiency_score is None
    assert state_after_lesson.proficiency_band == "untested"
    assert state_after_lesson.evidence_count == 0
    assert state_after_lesson.last_activity_at is not None

    # 2. Poor initial practice attempt (0/2 = 0%)
    state_attempt_1 = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="practice_quiz",
        source_id=201,
        answers=_answers(db_session, skill, topic, wrong=2),
        recorded_at=t1,
    )
    db_session.commit()
    assert state_attempt_1.proficiency_score == 0.0
    assert state_attempt_1.proficiency_band == "insufficient_evidence"
    assert state_attempt_1.confidence_score <= 0.65  # single-session cap

    # 3. Strong recent practice attempt (4/4 = 100%) lifts score above simple 50% average
    state_attempt_2 = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="practice_quiz",
        source_id=202,
        answers=_answers(db_session, skill, topic, right=4),
        recorded_at=t2,
    )
    db_session.commit()
    assert state_attempt_2.evidence_count == 2
    assert state_attempt_2.graded_questions_count == 6
    assert state_attempt_2.proficiency_score > 70.0
    assert state_attempt_2.confidence_level == "high"

    # 4. Another lesson_completed does NOT alter score, confidence, or progress history count
    hist_before = (
        db_session.query(SkillProgressHistory)
        .filter(SkillProgressHistory.user_id == me_id)
        .count()
    )
    state_after_lesson_2 = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="lesson_completed",
        source_id=102,
    )
    db_session.commit()
    hist_after = (
        db_session.query(SkillProgressHistory)
        .filter(SkillProgressHistory.user_id == me_id)
        .count()
    )
    assert state_after_lesson_2.proficiency_score == state_attempt_2.proficiency_score
    assert state_after_lesson_2.confidence_score == state_attempt_2.confidence_score
    assert hist_before == hist_after == 2


def test_topic_repeated_mistakes_detected_without_topic_proficiency_engine(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Kiran", email="kiran@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]

    skill = db_session.query(Skill).filter(Skill.slug == "database-fundamentals").first()
    topics = db_session.query(Topic).filter(Topic.skill_id == skill.id).all()
    assert len(topics) >= 2
    topic_strong, topic_weak = topics[0], topics[1]

    # Strong on topic_strong (2/2) + repeated mistakes on topic_weak (0/2 across 2 quizzes)
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_strong.id,
        source_type="practice_quiz",
        source_id=301,
        answers=_answers(db_session, skill, topic_strong, right=2),
    )
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_weak.id,
        source_type="practice_quiz",
        source_id=302,
        answers=_answers(db_session, skill, topic_weak, wrong=1),
    )
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_weak.id,
        source_type="practice_quiz",
        source_id=303,
        answers=_answers(db_session, skill, topic_weak, wrong=1),
    )
    db_session.commit()

    detail = client.get(
        f"/intelligence/skills/{skill.id}",
        headers=headers,
    ).json()
    by_topic = {t["topic_id"]: t for t in detail["topic_evidence"]}
    assert by_topic[topic_weak.id]["repeated_mistakes"] is True
    assert by_topic[topic_weak.id]["needs_revision"] is True
    assert by_topic[topic_strong.id]["repeated_mistakes"] is False
    assert by_topic[topic_strong.id]["needs_revision"] is False

    recs = client.get(
        "/intelligence/revision-recommendations",
        headers=headers,
    ).json()
    assert len(recs) == 1
    assert topic_weak.name in recs[0]["focus_topics"]
    assert "Repeated mistakes" in recs[0]["reason"]


def test_freshness_confidence_decay_and_idempotent_backfill(
    client: TestClient,
    db_session: Session,
):
    now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    assert compute_freshness_status(None, now=now) == "untested"
    assert compute_freshness_status(now - timedelta(days=14), now=now) == "fresh"
    assert compute_freshness_status(now - timedelta(days=15), now=now) == "aging"
    assert compute_freshness_status(now - timedelta(days=30), now=now) == "aging"
    assert compute_freshness_status(now - timedelta(days=31), now=now) == "stale"

    fresh_conf, fresh_lvl = compute_confidence(2, 6, now - timedelta(days=5), now=now)
    stale_conf, stale_lvl = compute_confidence(2, 6, now - timedelta(days=45), now=now)
    assert fresh_conf == 1.0 and fresh_lvl == "high"
    assert stale_conf == 0.65 and stale_lvl == "medium"

    # Simulate legacy submitted Phase 3 assessment without intelligence rows, then backfill twice
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Backfill", email="backfill@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    start_res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    ).json()
    client.post(
        f"/assessments/{start_res['id']}/submit",
        headers=headers,
        json={
            "answers": [
                {"assessment_question_id": q["id"], "submitted_answer": "WRONG"}
                for q in start_res["questions"]
            ]
        },
    )

    # Clear intelligence tables to simulate pre-Phase-4 data
    db_session.query(SkillProgressHistory).delete()
    db_session.query(LearningEvidenceQuestion).delete()
    db_session.query(LearningEvidence).delete()
    db_session.query(StudentSkillState).delete()
    db_session.commit()

    synced_first = backfill_intelligence_from_assessments(db_session)
    synced_second = backfill_intelligence_from_assessments(db_session)
    assert synced_first == 1
    assert synced_second == 0
    assert db_session.query(StudentSkillState).count() == 6
    assert db_session.query(SkillProgressHistory).count() == 6

    # Invalid skill_id returns 404
    assert client.get("/intelligence/skills/999999", headers=headers).status_code == 404
    assert client.get("/intelligence/progress?skill_id=999999", headers=headers).status_code == 404


def test_backfill_savepoint_isolation_partial_recovery_and_caller_transaction(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(
        client, name="Backfill Isolation", email="bf_iso@example.com"
    )
    me_id = client.get("/auth/me", headers=headers).json()["id"]
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    # Create 3 chronological submitted assessments
    assessment_ids: list[int] = []
    for _ in range(3):
        start_res = client.post(
            "/assessments",
            headers=headers,
            json={
                "career_field_id": field_id,
                "technology_path_id": path_id,
                "question_count": 6,
            },
        ).json()
        submit_res = client.post(
            f"/assessments/{start_res['id']}/submit",
            headers=headers,
            json={
                "answers": [
                    {"assessment_question_id": q["id"], "submitted_answer": "WRONG"}
                    for q in start_res["questions"]
                ]
            },
        )
        assert submit_res.status_code == 200
        assessment_ids.append(start_res["id"])

    # Clear intelligence tables to simulate un-backfilled history
    db_session.query(SkillProgressHistory).delete()
    db_session.query(LearningEvidenceQuestion).delete()
    db_session.query(LearningEvidence).delete()
    db_session.query(StudentSkillState).delete()
    db_session.commit()

    # Add an unrelated caller object in the same session; backfill must not commit it.
    caller_profile = StudentProfile(user_id=me_id, college="Uncommitted College")
    db_session.add(caller_profile)
    assert caller_profile in db_session.new

    original_sync = intelligence_service_module.record_assessment_intelligence
    target_conflict_id = assessment_ids[1]

    def sync_with_conflict_on_second(db: Session, assessment: Assessment) -> bool:
        if assessment.id == target_conflict_id:
            # Add partial row inside savepoint before failing to prove savepoint rollback
            any_skill = db.query(Skill).first()
            db.add(
                LearningEvidence(
                    user_id=assessment.user_id,
                    skill_id=any_skill.id,
                    topic_id=None,
                    source_type="baseline_assessment",
                    source_id=assessment.id,
                    affects_proficiency=True,
                    evidence_weight=1.0,
                    questions_total=1,
                    questions_correct=0,
                    score_percentage=0.0,
                )
            )
            db.flush()
            raise IntegrityError("simulated duplicate", None, None)
        return original_sync(db, assessment)

    monkeypatch.setattr(
        intelligence_service_module,
        "record_assessment_intelligence",
        sync_with_conflict_on_second,
    )

    synced_count = backfill_intelligence_from_assessments(db_session)
    assert synced_count == 2
    assert db_session.in_transaction() is True  # Outer caller transaction was NOT committed

    # Assessments #1 and #3 remain intact; #2 partial row was rolled back at savepoint
    synced_source_ids = {
        row[0]
        for row in db_session.query(LearningEvidence.source_id).distinct().all()
    }
    assert synced_source_ids == {assessment_ids[0], assessment_ids[2]}

    # Rolling back caller transaction also reverts caller_profile, proving no commit occurred
    db_session.rollback()
    assert db_session.query(StudentProfile).filter_by(user_id=me_id).first() is None

    # Now test partial failure (RuntimeError on #2) followed by safe rerun recovery
    monkeypatch.undo()
    db_session.query(SkillProgressHistory).delete()
    db_session.query(LearningEvidenceQuestion).delete()
    db_session.query(LearningEvidence).delete()
    db_session.query(StudentSkillState).delete()
    db_session.commit()

    def sync_with_runtime_error_on_second(db: Session, assessment: Assessment) -> bool:
        if assessment.id == target_conflict_id:
            raise RuntimeError("simulated crash during backfill")
        return original_sync(db, assessment)

    monkeypatch.setattr(
        intelligence_service_module,
        "record_assessment_intelligence",
        sync_with_runtime_error_on_second,
    )

    with pytest.raises(RuntimeError, match="simulated crash"):
        backfill_intelligence_from_assessments(db_session)

    # First assessment synchronized before #2 crashed remains intact in session
    partial_source_ids = {
        row[0]
        for row in db_session.query(LearningEvidence.source_id).distinct().all()
    }
    assert partial_source_ids == {assessment_ids[0]}

    # Restore and rerun: #1 is skipped idempotently, #2 and #3 complete cleanly
    monkeypatch.undo()
    resumed_count = backfill_intelligence_from_assessments(db_session)
    db_session.commit()
    assert resumed_count == 2
    final_source_ids = {
        row[0]
        for row in db_session.query(LearningEvidence.source_id).distinct().all()
    }
    assert final_source_ids == set(assessment_ids)
    # Every attempt is in the ledger, but only new evidence creates history.
    proficiency_changes = (
        db_session.query(LearningEvidence.source_id, LearningEvidence.skill_id)
        .filter(LearningEvidence.affects_proficiency.is_(True))
        .distinct()
        .count()
    )
    assert proficiency_changes >= 6
    assert db_session.query(SkillProgressHistory).count() == proficiency_changes


def test_zero_question_invalid_counts_and_duplicate_evidence_handling(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Validator", email="validator@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]
    skill = db_session.query(Skill).filter(Skill.slug == "database-fundamentals").first()
    topic = db_session.query(Topic).filter(Topic.skill_id == skill.id).first()

    other_skill = db_session.query(Skill).filter(Skill.slug == "caching").first()
    other_topic = (
        db_session.query(Topic)
        .filter(Topic.skill_id == skill.id, Topic.id != topic.id)
        .first()
    )
    valid = _answers(db_session, skill, topic, right=1)

    # Evidence that cannot be tied to real, matching questions must be rejected
    invalid_events = {
        "no answers": {"answers": []},
        "no source": {"answers": valid, "source_id": None},
        "same question twice": {"answers": valid * 2},
        "unknown question": {"answers": [AnsweredQuestion(999_999, True)]},
        "wrong skill": {"answers": _answers(db_session, other_skill, right=1)},
        "wrong topic": {"answers": _answers(db_session, skill, other_topic, right=1)},
        "lesson with answers": {"answers": valid, "source_type": "lesson_completed"},
    }
    for overrides in invalid_events.values():
        event = {"source_type": "practice_quiz", "source_id": 500, **overrides}
        with pytest.raises(InvalidEvidenceError):
            record_learning_evidence(
                db_session,
                user_id=me_id,
                skill_id=skill.id,
                topic_id=topic.id,
                **event,
            )
    assert db_session.query(LearningEvidence).count() == 0

    # Repeated lesson_completed updates activity only and is idempotent
    lesson_time_1 = datetime.now(timezone.utc) - timedelta(days=2)
    state1 = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="lesson_completed",
        source_id=701,
        recorded_at=lesson_time_1,
    )
    state2 = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="lesson_completed",
        source_id=701,
        recorded_at=datetime.now(timezone.utc),
    )
    db_session.commit()
    assert state1.proficiency_score is None
    assert state2.confidence_score == 0.0
    assert (
        db_session.query(LearningEvidence)
        .filter(
            LearningEvidence.user_id == me_id,
            LearningEvidence.source_type == "lesson_completed",
        )
        .count()
        == 1
    )
    assert db_session.query(SkillProgressHistory).filter_by(user_id=me_id).count() == 0

    # Duplicate practice_quiz event is idempotent via pre-check and DB constraint savepoint
    quiz_answers = _answers(db_session, skill, topic, right=2, wrong=1)
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="practice_quiz",
        source_id=801,
        answers=quiz_answers,
    )
    dup_state = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="practice_quiz",
        source_id=801,
        answers=quiz_answers,
    )
    assert dup_state.evidence_count == 1
    assert dup_state.graded_questions_count == 3
    assert dup_state.correct_questions_count == 2

    # Force DB unique constraint path by bypassing pre-check
    monkeypatch.setattr(
        intelligence_service_module, "_find_existing_evidence", lambda *a, **kw: None
    )
    constraint_state = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="practice_quiz",
        source_id=801,
        answers=quiz_answers,
    )
    monkeypatch.undo()

    # Session remains valid and counts were NOT inflated
    assert constraint_state.evidence_count == 1
    assert constraint_state.graded_questions_count == 3
    assert (
        db_session.query(SkillProgressHistory)
        .filter_by(user_id=me_id, skill_id=skill.id)
        .count()
        == 1
    )
    # Subsequent unrelated write works cleanly in same session
    next_state = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic.id,
        source_type="practice_quiz",
        source_id=802,
        answers=_answers(db_session, skill, topic, right=3),
    )
    db_session.commit()
    assert next_state.evidence_count == 2
    assert next_state.graded_questions_count == 6


def test_multiple_topic_slices_in_one_assessment_count_as_one_session(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="MultiTopic", email="multitopic@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    skill = db_session.query(Skill).filter(Skill.slug == "database-fundamentals").first()
    topics = db_session.query(Topic).filter(Topic.skill_id == skill.id).all()
    assert len(topics) >= 2
    q_topic_1 = db_session.query(Question).filter(Question.topic_id == topics[0].id).first()
    q_topic_2 = db_session.query(Question).filter(Question.topic_id == topics[1].id).first()
    assert q_topic_1 is not None and q_topic_2 is not None

    assessment = Assessment(
        user_id=me_id,
        career_field_id=field_id,
        technology_path_id=path_id,
        experience_level="Intermediate",
        attempt_number=1,
        status="submitted",
        submitted_at=datetime.now(timezone.utc),
    )
    db_session.add(assessment)
    db_session.flush()

    aq1 = AssessmentQuestion(
        assessment_id=assessment.id,
        question_id=q_topic_1.id,
        skill_id=skill.id,
        topic_id=topics[0].id,
        skill_scope="common",
        question_type=q_topic_1.question_type,
        difficulty=q_topic_1.difficulty,
        order_index=1,
        prompt_snapshot=q_topic_1.prompt,
        options_snapshot=q_topic_1.options,
        correct_answer_snapshot=q_topic_1.correct_answer,
        explanation_snapshot=q_topic_1.explanation,
    )
    aq2 = AssessmentQuestion(
        assessment_id=assessment.id,
        question_id=q_topic_2.id,
        skill_id=skill.id,
        topic_id=topics[1].id,
        skill_scope="common",
        question_type=q_topic_2.question_type,
        difficulty=q_topic_2.difficulty,
        order_index=2,
        prompt_snapshot=q_topic_2.prompt,
        options_snapshot=q_topic_2.options,
        correct_answer_snapshot=q_topic_2.correct_answer,
        explanation_snapshot=q_topic_2.explanation,
    )
    db_session.add_all([aq1, aq2])
    db_session.flush()

    db_session.add_all(
        [
            StudentAnswer(
                assessment_id=assessment.id,
                assessment_question_id=aq1.id,
                submitted_answer=aq1.correct_answer_snapshot,
                is_correct=True,
            ),
            StudentAnswer(
                assessment_id=assessment.id,
                assessment_question_id=aq2.id,
                submitted_answer="WRONG",
                is_correct=False,
            ),
        ]
    )
    db_session.flush()

    assert record_assessment_intelligence(db_session, assessment) is True
    db_session.commit()

    # Two topic evidence rows, but ONE session on StudentSkillState
    assert (
        db_session.query(LearningEvidence)
        .filter_by(user_id=me_id, skill_id=skill.id, source_id=assessment.id)
        .count()
        == 2
    )
    state = (
        db_session.query(StudentSkillState)
        .filter_by(user_id=me_id, skill_id=skill.id)
        .first()
    )
    assert state is not None
    assert state.evidence_count == 1
    assert state.graded_questions_count == 2
    assert state.correct_questions_count == 1
    assert state.proficiency_score == 50.0
    assert state.confidence_score <= 0.65


def test_declining_trajectory_and_mixed_source_weights(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Weights", email="weights@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]
    skills = db_session.query(Skill).limit(2).all()
    skill_decline, skill_mixed = skills[0], skills[1]

    t1 = datetime.now(timezone.utc) - timedelta(days=4)
    t2 = datetime.now(timezone.utc) - timedelta(days=1)

    # Declining trajectory: 100% -> 0% drops below 50% due to 0.80 recency decay
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill_decline.id,
        topic_id=None,
        source_type="baseline_assessment",
        source_id=9101,
        answers=_answers(db_session, skill_decline, right=4),
        recorded_at=t1,
    )
    declined = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill_decline.id,
        topic_id=None,
        source_type="baseline_assessment",
        source_id=9102,
        answers=_answers(db_session, skill_decline, wrong=4),
        recorded_at=t2,
    )
    # (100 * 0.8 + 0 * 1.0) / 1.8 = 44.44
    assert declined.proficiency_score == 44.44
    assert declined.proficiency_band == "needs_improvement"

    # Mixed source weights: tutor_check (0.5, 0%) then baseline_assessment (1.0, 100%)
    # Weights: tutor = 0.5 * 2 * 0.8 = 0.8; baseline = 1.0 * 2 * 1.0 = 2.0 -> 200 / 2.8 = 71.43
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill_mixed.id,
        topic_id=None,
        source_type="tutor_check",
        source_id=9201,
        answers=_answers(db_session, skill_mixed, wrong=2),
        recorded_at=t1,
    )
    mixed = record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill_mixed.id,
        topic_id=None,
        source_type="baseline_assessment",
        source_id=9202,
        answers=_answers(db_session, skill_mixed, right=2),
        recorded_at=t2,
    )
    db_session.commit()
    assert mixed.proficiency_score == 71.43
    assert mixed.proficiency_band == "moderate"


def test_submission_atomicity_when_intelligence_recording_fails(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Atomic", email="atomic@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    start_res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    ).json()

    def failing_sync(db: Session, assessment: Assessment) -> bool:
        raise RuntimeError("simulated intelligence failure")

    monkeypatch.setattr(
        assessment_service_module, "record_assessment_intelligence", failing_sync
    )

    with pytest.raises(RuntimeError, match="simulated intelligence failure"):
        client.post(
            f"/assessments/{start_res['id']}/submit",
            headers=headers,
            json={
                "answers": [
                    {"assessment_question_id": q["id"], "submitted_answer": None}
                    for q in start_res["questions"]
                ]
            },
        )

    db_session.expire_all()
    assessment = db_session.query(Assessment).filter_by(id=start_res["id"]).first()
    assert assessment is not None
    assert assessment.status == "in_progress"
    assert assessment.submitted_at is None
    assert (
        db_session.query(StudentAnswer).filter_by(assessment_id=assessment.id).count()
        == 0
    )
    assert (
        db_session.query(SkillAssessmentResult)
        .filter_by(assessment_id=assessment.id)
        .count()
        == 0
    )
    assert db_session.query(LearningEvidence).count() == 0


def test_topic_mistake_semantics_single_session_vs_repeated_sessions(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Topics", email="topics_sem@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]

    skill = db_session.query(Skill).filter(Skill.slug == "database-fundamentals").first()
    topics = db_session.query(Topic).filter(Topic.skill_id == skill.id).all()
    assert len(topics) >= 2
    topic_single_multi, topic_recovered = topics[0], topics[1]

    single_session_answers = _answers(
        db_session, skill, topic_single_multi, right=1, wrong=2
    )

    # Single session with 2 mistakes -> multiple_mistakes_in_session=True, repeated_mistakes=False
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_single_multi.id,
        source_type="practice_quiz",
        source_id=401,
        answers=single_session_answers,
    )
    # Duplicate call must NOT inflate counts or sessions_with_mistakes
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_single_multi.id,
        source_type="practice_quiz",
        source_id=401,
        answers=single_session_answers,
    )

    # Single mistake in session 1, then full mastery in session 2 -> needs_revision=False
    t_old = datetime.now(timezone.utc) - timedelta(days=3)
    t_new = datetime.now(timezone.utc) - timedelta(days=1)
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_recovered.id,
        source_type="practice_quiz",
        source_id=402,
        answers=_answers(db_session, skill, topic_recovered, right=1, wrong=1),
        recorded_at=t_old,
    )
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=skill.id,
        topic_id=topic_recovered.id,
        source_type="practice_quiz",
        source_id=403,
        answers=_answers(db_session, skill, topic_recovered, right=2),
        recorded_at=t_new,
    )
    db_session.commit()

    detail = client.get(f"/intelligence/skills/{skill.id}", headers=headers).json()
    by_topic = {t["topic_id"]: t for t in detail["topic_evidence"]}

    single_row = by_topic[topic_single_multi.id]
    assert single_row["questions_total"] == 3
    assert single_row["questions_incorrect"] == 2
    assert single_row["sessions_with_mistakes"] == 1
    assert single_row["multiple_mistakes_in_session"] is True
    assert single_row["repeated_mistakes"] is False
    assert single_row["needs_revision"] is True

    recovered_row = by_topic[topic_recovered.id]
    assert recovered_row["sessions_with_mistakes"] == 1
    assert recovered_row["multiple_mistakes_in_session"] is False
    assert recovered_row["repeated_mistakes"] is False
    assert recovered_row["needs_revision"] is False


def test_untested_skill_detail_and_filtered_progress_endpoint(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Untested", email="untested@example.com")
    me_id = client.get("/auth/me", headers=headers).json()["id"]
    skills = db_session.query(Skill).order_by(Skill.id.asc()).limit(2).all()
    untested_skill, assessed_skill = skills[0], skills[1]

    # Record lesson_completed on untested_skill + graded quiz on assessed_skill
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=untested_skill.id,
        topic_id=None,
        source_type="lesson_completed",
        source_id=601,
    )
    record_learning_evidence(
        db_session,
        user_id=me_id,
        skill_id=assessed_skill.id,
        topic_id=None,
        source_type="practice_quiz",
        source_id=602,
        answers=_answers(db_session, assessed_skill, right=2),
    )
    db_session.commit()

    untested_detail = client.get(
        f"/intelligence/skills/{untested_skill.id}", headers=headers
    )
    assert untested_detail.status_code == 200
    payload = untested_detail.json()
    assert payload["skill"]["proficiency_score"] is None
    assert payload["skill"]["proficiency_band"] == "untested"
    assert payload["skill"]["confidence_score"] == 0.0
    assert payload["skill"]["freshness_status"] == "untested"
    assert payload["skill"]["last_activity_at"] is not None
    assert payload["progress_history"] == []

    # Filtered progress returns only assessed_skill history
    filtered_prog = client.get(
        f"/intelligence/progress?skill_id={assessed_skill.id}",
        headers=headers,
    )
    assert filtered_prog.status_code == 200
    hist = filtered_prog.json()["history"]
    assert len(hist) == 1
    assert hist[0]["skill_id"] == assessed_skill.id
