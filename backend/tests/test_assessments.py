from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.models.assessment import AssessmentQuestion, StudentAnswer
from app.models.catalog import (
    CareerField,
    CareerFieldSkill,
    Question,
    Skill,
    TechnologyPath,
    TechnologyPathSkill,
    Topic,
)
from app.models.intelligence import LearningEvidence
from app.services.scoring import classify_proficiency_band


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


def test_assessment_endpoints_require_auth(client: TestClient):
    assert (
        client.post(
            "/assessments",
            json={"career_field_id": 1, "technology_path_id": 1},
        ).status_code
        == 401
    )
    assert client.get("/assessments").status_code == 401
    assert client.get("/assessments/1").status_code == 401
    assert client.post("/assessments/1/submit", json={"answers": []}).status_code == 401
    assert client.get("/assessments/1/results").status_code == 401


def test_start_assessment_selects_common_and_path_questions_without_answer_keys(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Asha", email="asha@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "Beginner",
            "question_count": 10,
        },
    )

    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "in_progress"
    assert data["attempt_number"] == 1
    assert data["experience_level"] == "beginner"
    assert data["total_questions"] == 10
    assert len(data["questions"]) == 10

    scopes = {q["skill_scope"] for q in data["questions"]}
    assert scopes == {"common", "path_specific"}

    # Ensure answer keys and explanations are never leaked while in_progress
    for q in data["questions"]:
        assert "correct_answer" not in q
        assert "correct_answer_snapshot" not in q
        assert "explanation" not in q


def test_submit_assessment_grades_deterministically_and_builds_gap_report(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Ravi", email="ravi@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    start_res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "Intermediate",
            "question_count": 10,
        },
    )
    assert start_res.status_code == 201
    assessment = start_res.json()
    assessment_id = assessment["id"]

    # Results cannot be fetched prior to submission
    pre_results = client.get(
        f"/assessments/{assessment_id}/results",
        headers=headers,
    )
    assert pre_results.status_code == 409

    # Build answers: answer common questions correctly, path_specific questions wrongly
    from app.models.assessment import AssessmentQuestion

    aq_rows = {
        row.id: row
        for row in db_session.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == assessment_id)
        .all()
    }

    submitted_answers = []
    expected_correct = 0
    for q in assessment["questions"]:
        aq = aq_rows[q["id"]]
        if q["skill_scope"] == "common":
            submitted_answers.append(
                {
                    "assessment_question_id": q["id"],
                    "submitted_answer": aq.correct_answer_snapshot.lower(),
                }
            )
            expected_correct += 1
        else:
            submitted_answers.append(
                {
                    "assessment_question_id": q["id"],
                    "submitted_answer": "WRONG_ANSWER",
                }
            )

    submit_res = client.post(
        f"/assessments/{assessment_id}/submit",
        headers=headers,
        json={"answers": submitted_answers},
    )
    assert submit_res.status_code == 200
    result_data = submit_res.json()

    assert result_data["assessment"]["status"] == "submitted"
    assert result_data["assessment"]["correct_count"] == expected_correct
    assert result_data["skill_gap_report"]["common_skills_score"] == 100.0
    assert result_data["skill_gap_report"]["path_specific_skills_score"] == 0.0
    # One question per skill is too little evidence to call anything a gap
    assert result_data["skill_gap_report"]["gap_skills"] == []
    assert len(result_data["skill_gap_report"]["insufficient_evidence_skills"]) == 10
    assert all(r["score_percentage"] is None for r in result_data["skill_results"])
    assert not any(r["is_gap"] for r in result_data["skill_results"])
    assert len(result_data["skill_gap_report"]["recommended_next_steps"]) >= 1
    assert len(result_data["question_reviews"]) == 10

    # Duplicate submission must be rejected with 409
    resubmit = client.post(
        f"/assessments/{assessment_id}/submit",
        headers=headers,
        json={"answers": submitted_answers},
    )
    assert resubmit.status_code == 409

    # GET /results matches submitted result
    get_res = client.get(
        f"/assessments/{assessment_id}/results",
        headers=headers,
    )
    assert get_res.status_code == 200
    assert get_res.json()["assessment"]["correct_count"] == expected_correct


def test_assessment_ownership_isolation_and_retake_tracking(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers_a = _register_and_login(client, name="User A", email="usera@example.com")
    headers_b = _register_and_login(client, name="User B", email="userb@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    start_a = client.post(
        "/assessments",
        headers=headers_a,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    )
    assert start_a.status_code == 201
    assessment_a_id = start_a.json()["id"]

    # User B cannot view, submit, or read results for User A's assessment
    assert client.get(f"/assessments/{assessment_a_id}", headers=headers_b).status_code == 404
    assert (
        client.post(
            f"/assessments/{assessment_a_id}/submit",
            headers=headers_b,
            json={
                "answers": [
                    {
                        "assessment_question_id": start_a.json()["questions"][0]["id"],
                        "submitted_answer": "A",
                    }
                ]
            },
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/assessments/{assessment_a_id}/results",
            headers=headers_b,
        ).status_code
        == 404
    )
    assert client.get("/assessments", headers=headers_b).json() == []

    # User A cannot start a duplicate in_progress assessment without force_new
    dup_start = client.post(
        "/assessments",
        headers=headers_a,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    )
    assert dup_start.status_code == 409

    # With force_new=True, old one is abandoned and attempt_number increments
    force_start = client.post(
        "/assessments",
        headers=headers_a,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
            "force_new": True,
        },
    )
    assert force_start.status_code == 201
    assert force_start.json()["attempt_number"] == 2

    history = client.get("/assessments", headers=headers_a).json()
    assert len(history) == 2
    statuses = {h["id"]: h["status"] for h in history}
    assert statuses[assessment_a_id] == "abandoned"


def test_invalid_answer_payload_and_historical_snapshot_preservation(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Meera", email="meera@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    start_res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    )
    assessment = start_res.json()
    assessment_id = assessment["id"]
    first_q = assessment["questions"][0]
    original_prompt = first_q["prompt"]

    # Mutate underlying question in bank after assessment creation
    aq = (
        db_session.query(AssessmentQuestion)
        .filter(AssessmentQuestion.id == first_q["id"])
        .first()
    )
    bank_question = (
        db_session.query(Question).filter(Question.id == aq.question_id).first()
    )
    bank_question.prompt = "MODIFIED BANK PROMPT"
    bank_question.is_active = False
    db_session.commit()

    # Foreign question ID rejected with 422
    bad_submit = client.post(
        f"/assessments/{assessment_id}/submit",
        headers=headers,
        json={
            "answers": [
                {"assessment_question_id": 999999, "submitted_answer": "A"}
            ]
        },
    )
    assert bad_submit.status_code == 422

    # Partial submission (only answering first question) evaluates cleanly
    partial_submit = client.post(
        f"/assessments/{assessment_id}/submit",
        headers=headers,
        json={
            "answers": [
                {
                    "assessment_question_id": first_q["id"],
                    "submitted_answer": aq.correct_answer_snapshot,
                }
            ]
        },
    )
    assert partial_submit.status_code == 200
    data = partial_submit.json()
    assert data["assessment"]["correct_count"] == 1
    assert data["assessment"]["total_questions"] == 6
    assert data["question_reviews"][0]["prompt"] == original_prompt


def test_six_question_assessment_interleaves_common_and_path_specific_skills(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Quick", email="quick@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "beginner",
            "question_count": 6,
        },
    )
    assert res.status_code == 201
    questions = res.json()["questions"]
    assert len(questions) == 6

    common_qs = [q for q in questions if q["skill_scope"] == "common"]
    path_qs = [q for q in questions if q["skill_scope"] == "path_specific"]
    assert len(common_qs) == 3
    assert len(path_qs) == 3

    # Every selected question covers a distinct skill before repeating any skill
    skill_ids = [q["skill_id"] for q in questions]
    assert len(set(skill_ids)) == 6


def test_difficulty_spread_across_common_and_path_specific_skills(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Spread", email="spread@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    beginner_res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "beginner",
            "question_count": 10,
        },
    )
    assert beginner_res.status_code == 201
    beginner_qs = beginner_res.json()["questions"]
    path_diffs = [q["difficulty"] for q in beginner_qs if q["skill_scope"] == "path_specific"]
    common_diffs = [q["difficulty"] for q in beginner_qs if q["skill_scope"] == "common"]
    assert "beginner" in path_diffs
    assert "beginner" in common_diffs

    # Advanced assessment for another user prioritizes advanced & intermediate
    headers_adv = _register_and_login(client, name="Adv", email="adv@example.com")
    adv_res = client.post(
        "/assessments",
        headers=headers_adv,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "advanced",
            "question_count": 10,
        },
    )
    assert adv_res.status_code == 201
    adv_qs = adv_res.json()["questions"]
    assert sum(1 for q in adv_qs if q["difficulty"] == "advanced") == 5
    assert sum(1 for q in adv_qs if q["difficulty"] == "intermediate") == 4


def _option_key(question: dict, text: str) -> str:
    """Options are shuffled, so find the letter that shows this text."""
    return next(o["key"] for o in question["options"] if o["text"] == text)


def test_proficiency_bands_exact_boundaries_and_mutual_exclusivity(
    client: TestClient,
    db_session: Session,
):
    # Direct boundary unit assertions, with ample evidence
    def classify(score: float) -> str:
        return classify_proficiency_band(score, question_count=10, evidence_units=10.0)

    assert classify(49.99) == "needs_improvement"
    assert classify(50.0) == "developing"
    assert classify(69.99) == "developing"
    assert classify(70.0) == "moderate"
    assert classify(84.99) == "moderate"
    assert classify(85.0) == "strong"
    assert classify(100.0) == "strong"

    # Build a custom track with exact question counts to hit 50%, 70%, 85%, and 25%
    field = CareerField(slug="test-field", name="Test Field")
    db_session.add(field)
    db_session.flush()
    path = TechnologyPath(
        career_field_id=field.id,
        slug="test-path",
        name="Test Path",
    )
    db_session.add(path)
    db_session.flush()

    def _add_skill_with_questions(slug: str, name: str, scope: str, count: int) -> Skill:
        skill = Skill(slug=slug, name=name)
        db_session.add(skill)
        db_session.flush()
        if scope == "common":
            db_session.add(CareerFieldSkill(career_field_id=field.id, skill_id=skill.id))
        else:
            db_session.add(TechnologyPathSkill(technology_path_id=path.id, skill_id=skill.id))
        topic = Topic(skill_id=skill.id, slug=f"{slug}-t", name=f"{name} Topic")
        db_session.add(topic)
        db_session.flush()
        for idx in range(count):
            db_session.add(
                Question(
                    skill_id=skill.id,
                    topic_id=topic.id,
                    question_type="mcq",
                    difficulty="beginner",
                    prompt=f"{name} Q{idx + 1}",
                    options=[{"key": "A", "text": "Opt A"}, {"key": "B", "text": "Opt B"}],
                    correct_answer="A",
                    is_active=True,
                )
            )
        db_session.flush()
        return skill

    # Assessment 1: 10 questions on Skill 50% + 10 questions on Skill 70% = 20
    s_50 = _add_skill_with_questions("skill-50", "Skill Fifty", "common", 10)
    s_70 = _add_skill_with_questions("skill-70", "Skill Seventy", "path_specific", 10)
    db_session.commit()

    headers = _register_and_login(client, name="Bounds", email="bounds@example.com")
    start_1 = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field.id,
            "technology_path_id": path.id,
            "question_count": 20,
        },
    ).json()

    answers_1 = []
    counts = {s_50.id: 0, s_70.id: 0}
    targets = {s_50.id: 5, s_70.id: 7}
    for q in start_1["questions"]:
        sid = q["skill_id"]
        correct = counts[sid] < targets[sid]
        counts[sid] += 1
        answers_1.append(
            {
                "assessment_question_id": q["id"],
                "submitted_answer": _option_key(q, "Opt A" if correct else "Opt B"),
            }
        )

    res_1 = client.post(
        f"/assessments/{start_1['id']}/submit",
        headers=headers,
        json={"answers": answers_1},
    ).json()

    by_name_1 = {r["skill_name"]: r for r in res_1["skill_results"]}
    assert by_name_1["Skill Fifty"]["score_percentage"] == 50.0
    assert by_name_1["Skill Fifty"]["proficiency_band"] == "developing"
    assert by_name_1["Skill Fifty"]["is_gap"] is True
    assert by_name_1["Skill Seventy"]["score_percentage"] == 70.0
    assert by_name_1["Skill Seventy"]["proficiency_band"] == "moderate"
    assert by_name_1["Skill Seventy"]["is_gap"] is False

    gap_report_1 = res_1["skill_gap_report"]
    assert gap_report_1["developing_skills"] == ["Skill Fifty"]
    assert gap_report_1["moderate_skills"] == ["Skill Seventy"]
    assert gap_report_1["gap_skills"] == []
    assert gap_report_1["strong_skills"] == []

    # Assessment 2 on a second path with 20 questions on Skill 85% + 4 on Skill 25%
    path2 = TechnologyPath(career_field_id=field.id, slug="test-path-2", name="Test Path 2")
    db_session.add(path2)
    db_session.flush()
    s_85 = _add_skill_with_questions("skill-85", "Skill EightyFive", "path_specific", 20)
    db_session.query(TechnologyPathSkill).filter(
        TechnologyPathSkill.skill_id == s_85.id
    ).update({"technology_path_id": path2.id})
    s_25 = _add_skill_with_questions("skill-25", "Skill TwentyFive", "path_specific", 4)
    db_session.query(TechnologyPathSkill).filter(
        TechnologyPathSkill.skill_id == s_25.id
    ).update({"technology_path_id": path2.id})
    db_session.commit()

    # Wait: path2 also inherits field's common skill s_50 (10 questions), so keep only path2's 24 by creating a clean field
    field2 = CareerField(slug="test-field-2", name="Test Field 2")
    db_session.add(field2)
    db_session.flush()
    path2.career_field_id = field2.id
    db_session.commit()

    start_2 = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field2.id,
            "technology_path_id": path2.id,
            "question_count": 24,
        },
    ).json()

    answers_2 = []
    counts2 = {s_85.id: 0, s_25.id: 0}
    targets2 = {s_85.id: 17, s_25.id: 1}
    for q in start_2["questions"]:
        sid = q["skill_id"]
        correct = counts2[sid] < targets2[sid]
        counts2[sid] += 1
        answers_2.append(
            {
                "assessment_question_id": q["id"],
                "submitted_answer": _option_key(q, "Opt A" if correct else "Opt B"),
            }
        )

    res_2 = client.post(
        f"/assessments/{start_2['id']}/submit",
        headers=headers,
        json={"answers": answers_2},
    ).json()

    by_name_2 = {r["skill_name"]: r for r in res_2["skill_results"]}
    assert by_name_2["Skill EightyFive"]["score_percentage"] == 85.0
    assert by_name_2["Skill EightyFive"]["proficiency_band"] == "strong"
    assert by_name_2["Skill EightyFive"]["is_gap"] is False
    assert by_name_2["Skill TwentyFive"]["score_percentage"] == 25.0
    assert by_name_2["Skill TwentyFive"]["proficiency_band"] == "needs_improvement"
    assert by_name_2["Skill TwentyFive"]["is_gap"] is True

    gap_report_2 = res_2["skill_gap_report"]
    all_bucketed = (
        gap_report_2["strong_skills"]
        + gap_report_2["moderate_skills"]
        + gap_report_2["developing_skills"]
        + gap_report_2["gap_skills"]
    )
    assert len(all_bucketed) == len(set(all_bucketed)) == len(res_2["skill_results"])
    assert gap_report_2["strong_skills"] == ["Skill EightyFive"]
    assert gap_report_2["gap_skills"] == ["Skill TwentyFive"]


def test_objective_accepted_answers_and_whitespace_normalization(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Obj", email="obj@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    # Use advanced level so objective questions (e.g., sqlalchemy selectinload) are selected
    start_res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "advanced",
            "question_count": 12,
        },
    ).json()

    aqs = (
        db_session.query(AssessmentQuestion)
        .filter(AssessmentQuestion.assessment_id == start_res["id"])
        .all()
    )
    obj_q = next(q for q in aqs if q.question_type == "objective" and q.accepted_answers_snapshot)

    answers = []
    for q in aqs:
        if q.id == obj_q.id:
            alias = q.accepted_answers_snapshot[0]
            answers.append(
                {
                    "assessment_question_id": q.id,
                    "submitted_answer": f"   {alias.upper()}  ",
                }
            )
        else:
            answers.append(
                {
                    "assessment_question_id": q.id,
                    "submitted_answer": None,
                }
            )

    submit_res = client.post(
        f"/assessments/{start_res['id']}/submit",
        headers=headers,
        json={"answers": answers},
    )
    assert submit_res.status_code == 200
    reviews = {
        r["assessment_question_id"]: r for r in submit_res.json()["question_reviews"]
    }
    assert reviews[obj_q.id]["is_correct"] is True
    assert reviews[obj_q.id]["submitted_answer"] == obj_q.accepted_answers_snapshot[0].upper()


def test_submission_validation_min_question_count_experience_inheritance_and_abandoned_state(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Policy", email="policy@example.com")
    field_id, path_id = _get_backend_fastapi_ids(db_session)

    # Minimum question count < 6 rejected
    too_small = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 5,
        },
    )
    assert too_small.status_code == 422

    # Save StudentProfile experience_level and verify inheritance when omitted
    profile_res = client.post(
        "/profiles/me",
        headers=headers,
        json={"experience_level": "Intermediate"},
    )
    assert profile_res.status_code == 201

    started = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
    )
    assert started.status_code == 201
    first_id = started.json()["id"]
    assert started.json()["experience_level"] == "intermediate"

    # Empty answers array rejected with 422
    empty_submit = client.post(
        f"/assessments/{first_id}/submit",
        headers=headers,
        json={"answers": []},
    )
    assert empty_submit.status_code == 422

    # Abandon via force_new=True and verify abandoned assessment blocks submit & results
    second = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
            "force_new": True,
        },
    )
    assert second.status_code == 201

    assert (
        client.post(
            f"/assessments/{first_id}/submit",
            headers=headers,
            json={"answers": [{"assessment_question_id": started.json()["questions"][0]["id"], "submitted_answer": "A"}]},
        ).status_code
        == 409
    )
    assert (
        client.get(f"/assessments/{first_id}/results", headers=headers).status_code
        == 409
    )


def test_insufficient_questions_graceful_cap_and_untested_skills(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Fallback", email="fallback@example.com")

    field = (
        db_session.query(CareerField)
        .filter(CareerField.slug == "backend-engineering")
        .first()
    )
    spring_path = (
        db_session.query(TechnologyPath)
        .filter(TechnologyPath.slug == "java-spring-boot")
        .first()
    )

    # Request 6 questions out of 9 mapped skills -> 3 skills are reported as untested
    res = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field.id,
            "technology_path_id": spring_path.id,
            "experience_level": "beginner",
            "question_count": 6,
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["total_questions"] == 6

    submit_res = client.post(
        f"/assessments/{data['id']}/submit",
        headers=headers,
        json={
            "answers": [
                {"assessment_question_id": q["id"], "submitted_answer": None}
                for q in data["questions"]
            ]
        },
    )
    assert submit_res.status_code == 200
    assert len(submit_res.json()["skill_gap_report"]["untested_skills"]) == 3


def _start_assessment(
    client: TestClient, db_session: Session, headers: dict[str, str]
) -> dict:
    field_id, path_id = _get_backend_fastapi_ids(db_session)
    response = client.post(
        "/assessments",
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "question_count": 6,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def _drafts(client: TestClient, assessment_id: int, headers: dict[str, str]) -> list:
    detail = client.get(f"/assessments/{assessment_id}", headers=headers).json()
    return [question["draft_answer"] for question in detail["questions"]]


def test_answers_are_kept_until_submission_and_never_graded(
    client: TestClient, db_session: Session
):
    seed_assessment_catalog(db_session)
    headers = _register_and_login(client, name="Draft", email="draft@example.com")
    assessment = _start_assessment(client, db_session, headers)
    url = f"/assessments/{assessment['id']}"
    ids = [question["id"] for question in assessment["questions"]]
    assert _drafts(client, assessment["id"], headers) == [None] * 6

    def save(*answers: tuple[int, str | None]) -> int:
        return client.put(
            f"{url}/draft-answers",
            json={
                "answers": [
                    {"assessment_question_id": qid, "submitted_answer": text}
                    for qid, text in answers
                ]
            },
            headers=headers,
        ).status_code

    assert save((ids[0], "A"), (ids[1], "B")) == 204
    # A later save changes only the questions it names, and can clear one.
    assert save((ids[0], "C"), (ids[1], "")) == 204
    assert save((ids[2], "D")) == 204
    assert _drafts(client, assessment["id"], headers) == ["C", None, "D", None, None, None]

    # Saving is not answering: nothing is graded and no evidence exists.
    assert db_session.query(StudentAnswer).count() == 0
    assert db_session.query(LearningEvidence).count() == 0

    # Submitting grades exactly what was sent, not what was saved earlier.
    submitted = client.post(
        f"{url}/submit",
        json={"answers": [{"assessment_question_id": ids[0], "submitted_answer": "B"}]},
        headers=headers,
    )
    assert submitted.status_code == 200
    reviews = submitted.json()["question_reviews"]
    assert [review["submitted_answer"] for review in reviews] == ["B"] + [None] * 5
    assert _drafts(client, assessment["id"], headers) == [None] * 6

    # A save that arrives after submission is refused.
    assert save((ids[0], "A")) == 409
    assert _drafts(client, assessment["id"], headers) == [None] * 6


def test_saving_answers_is_limited_to_the_students_own_questions(
    client: TestClient, db_session: Session
):
    seed_assessment_catalog(db_session)
    owner = _register_and_login(client, name="Owner", email="owner.d@example.com")
    other = _register_and_login(client, name="Other", email="other.d@example.com")
    assessment = _start_assessment(client, db_session, owner)
    foreign = _start_assessment(client, db_session, other)
    url = f"/assessments/{assessment['id']}/draft-answers"
    own_id = assessment["questions"][0]["id"]

    def body(*answers: tuple[int, str]) -> dict:
        return {
            "answers": [
                {"assessment_question_id": qid, "submitted_answer": text}
                for qid, text in answers
            ]
        }

    client.cookies.clear()
    assert client.put(url, json=body((own_id, "A"))).status_code == 401
    assert client.put(url, json=body((own_id, "A")), headers=other).status_code == 404
    # One wrong question refuses the whole request.
    mixed = body((own_id, "A"), (foreign["questions"][0]["id"], "A"))
    assert client.put(url, json=mixed, headers=owner).status_code == 422
    too_long = body((own_id, "x" * 256))
    assert client.put(url, json=too_long, headers=owner).status_code == 422
    repeated = body((own_id, "A"), (own_id, "B"))
    assert client.put(url, json=repeated, headers=owner).status_code == 422
    assert _drafts(client, assessment["id"], owner) == [None] * 6
