"""Adversarial security regression tests: answer keys, sessions, CSRF, IDOR."""

import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.sessions import APP_HEADER, COOKIE_NAME
from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.models.agent_run import AgentRun, AgentStep
from app.models.catalog import CareerField, TechnologyPath
from app.models.user import User

PASSWORD = "StrongPassword123!"
FORBIDDEN_ANSWER_FIELDS = (
    "correct_answer",
    "accepted_answers",
    "correct_answer_snapshot",
    "accepted_answers_snapshot",
    "explanation",
    "explanation_snapshot",
)


def _register_and_auth(client: TestClient, *, name: str, email: str) -> dict[str, str]:
    reg = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": PASSWORD},
    )
    assert reg.status_code == 201
    login = client.post(
        "/auth/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _seed_path(db_session: Session) -> tuple[int, int]:
    seed_assessment_catalog(db_session)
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


def test_answer_keys_never_exposed_before_submission(
    client: TestClient, db_session: Session
):
    field_id, path_id = _seed_path(db_session)
    headers = _register_and_auth(
        client, name="Student A", email=f"key_guard_{uuid.uuid4().hex[:8]}@example.com"
    )

    started = client.post(
        "/assessments",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "Beginner",
            "question_count": 6,
        },
    )
    assert started.status_code == 201
    assessment = started.json()
    assessment_id = assessment["id"]

    for question in assessment["questions"]:
        for key in FORBIDDEN_ANSWER_FIELDS:
            assert key not in question

    detail = client.get(f"/assessments/{assessment_id}", headers=headers)
    assert detail.status_code == 200
    serialized_detail = json.dumps(detail.json())
    for key in FORBIDDEN_ANSWER_FIELDS:
        assert f'"{key}"' not in serialized_detail

    draft_resp = client.put(
        f"/assessments/{assessment_id}/draft-answers",
        headers=headers,
        json={
            "answers": [
                {
                    "assessment_question_id": assessment["questions"][0]["id"],
                    "submitted_answer": "A",
                }
            ]
        },
    )
    assert draft_resp.status_code == 204

    early_results = client.get(
        f"/assessments/{assessment_id}/results", headers=headers
    )
    assert early_results.status_code == 409


def test_session_logout_revocation_inactive_user_and_csrf(
    client: TestClient, db_session: Session
):
    email = f"session_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/auth/register",
        json={"name": "Session Student", "email": email, "password": PASSWORD},
    )
    assert reg.status_code == 201

    sign_in = client.post(
        "/auth/session",
        data={"username": email, "password": PASSWORD},
    )
    assert sign_in.status_code == 200
    cookie = sign_in.cookies.get(COOKIE_NAME)
    assert cookie
    assert client.get("/auth/me").status_code == 200

    # Unsafe request with session cookie but missing CSRF header must be refused.
    no_csrf = client.post(
        "/opportunities",
        json={
            "title": "Blocked Job",
            "company_name": "Acme",
            "job_description": "Build REST APIs with Python and FastAPI.",
        },
    )
    assert no_csrf.status_code == 403

    # Logout invalidates session server-side even if the copied cookie is replayed.
    out = client.delete("/auth/session", headers={APP_HEADER: "1"})
    assert out.status_code == 204
    client.cookies.set(COOKIE_NAME, cookie)
    assert client.get("/auth/me").status_code == 401

    # Re-login works, then deactivating the user immediately blocks the active session.
    client.cookies.clear()
    re_login = client.post(
        "/auth/session",
        data={"username": email, "password": PASSWORD},
    )
    assert re_login.status_code == 200
    assert client.get("/auth/me").status_code == 200

    user = db_session.query(User).filter(User.email == email).first()
    assert user is not None
    user.is_active = False
    db_session.commit()
    assert client.get("/auth/me").status_code == 403


def test_cross_student_ownership_isolation_across_all_resources(
    client: TestClient, db_session: Session
):
    field_id, path_id = _seed_path(db_session)
    headers_a = _register_and_auth(
        client, name="Student A", email=f"own_a_{uuid.uuid4().hex[:8]}@example.com"
    )
    headers_b = _register_and_auth(
        client, name="Student B", email=f"own_b_{uuid.uuid4().hex[:8]}@example.com"
    )

    # Set Student A profile and submit an assessment so intelligence data exists.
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
    assert (
        client.post(
            "/profiles/me",
            headers=headers_b,
            json={
                "career_field_id": field_id,
                "technology_path_id": path_id,
                "experience_level": "Beginner",
            },
        ).status_code
        == 201
    )

    assess_a = client.post(
        "/assessments",
        headers=headers_a,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "Beginner",
            "question_count": 6,
        },
    )
    assert assess_a.status_code == 201
    a_assess = assess_a.json()
    a_assess_id = a_assess["id"]
    a_q_id = a_assess["questions"][0]["id"]

    # Student B cannot read, save draft, submit, or view results of Student A's assessment.
    assert client.get(f"/assessments/{a_assess_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/assessments/{a_assess_id}/draft-answers",
            headers=headers_b,
            json={"answers": [{"assessment_question_id": a_q_id, "submitted_answer": "A"}]},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/assessments/{a_assess_id}/submit",
            headers=headers_b,
            json={"answers": [{"assessment_question_id": a_q_id, "submitted_answer": "A"}]},
        ).status_code
        == 404
    )

    # Student B cannot inject Student A's assessment_question_id into B's own submission.
    assess_b = client.post(
        "/assessments",
        headers=headers_b,
        json={
            "career_field_id": field_id,
            "technology_path_id": path_id,
            "experience_level": "Beginner",
            "question_count": 6,
        },
    )
    assert assess_b.status_code == 201
    b_assess_id = assess_b.json()["id"]
    cross_q_submit = client.post(
        f"/assessments/{b_assess_id}/submit",
        headers=headers_b,
        json={"answers": [{"assessment_question_id": a_q_id, "submitted_answer": "A"}]},
    )
    assert cross_q_submit.status_code == 422

    cross_q_draft = client.put(
        f"/assessments/{b_assess_id}/draft-answers",
        headers=headers_b,
        json={
            "answers": [
                {
                    "assessment_question_id": assess_b.json()["questions"][0]["id"],
                    "submitted_answer": "A",
                },
                {"assessment_question_id": a_q_id, "submitted_answer": "A"},
            ]
        },
    )
    assert cross_q_draft.status_code == 422

    # Student A submits A's assessment, Student B cannot inspect A's results.
    assert (
        client.post(
            f"/assessments/{a_assess_id}/submit",
            headers=headers_a,
            json={"answers": [{"assessment_question_id": a_q_id, "submitted_answer": "A"}]},
        ).status_code
        == 200
    )
    assert (
        client.get(f"/assessments/{a_assess_id}/results", headers=headers_b).status_code
        == 404
    )

    # Student B's intelligence endpoints must remain empty/untested despite A's submission.
    b_intel = client.get("/intelligence/skills", headers=headers_b)
    assert b_intel.status_code == 200
    assert all(item["proficiency_band"] == "untested" for item in b_intel.json()["skills"])
    b_progress = client.get("/intelligence/progress", headers=headers_b)
    assert b_progress.status_code == 200
    assert b_progress.json()["history"] == []

    # Student A creates an opportunity + requirement; Student B cannot read/modify any sub-resource.
    opp_resp = client.post(
        "/opportunities",
        headers=headers_a,
        json={
            "title": "Backend Intern",
            "company_name": "Acme Corp",
            "job_description": "Need FastAPI and SQLAlchemy.",
            "application_deadline": "2027-02-15",
        },
    )
    assert opp_resp.status_code == 201
    opp_id = opp_resp.json()["id"]

    req_resp = client.post(
        f"/opportunities/{opp_id}/requirements",
        headers=headers_a,
        json={
            "text": "FastAPI",
            "kind": "skill",
            "importance": "required",
        },
    )
    assert req_resp.status_code == 201
    req_id = req_resp.json()["id"]

    assert client.get(f"/opportunities/{opp_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/opportunities/{opp_id}",
            headers=headers_b,
            json={
                "title": "Hijacked",
                "company_name": "Evil",
                "job_description": "Hijacked description.",
            },
        ).status_code
        == 404
    )
    assert client.delete(f"/opportunities/{opp_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/opportunities/{opp_id}/application-status",
            headers=headers_b,
            json={"application_status": "applied"},
        ).status_code
        == 404
    )
    assert (
        client.get(f"/opportunities/{opp_id}/requirements", headers=headers_b).status_code
        == 404
    )
    assert (
        client.put(
            f"/opportunities/{opp_id}/requirements/{req_id}",
            headers=headers_b,
            json={"text": "Docker", "kind": "skill", "importance": "required"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/opportunities/{opp_id}/requirements/{req_id}", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.get(f"/opportunities/{opp_id}/gap-report", headers=headers_b).status_code
        == 404
    )
    assert (
        client.get(f"/opportunities/{opp_id}/plan?today=2026-12-18", headers=headers_b).status_code
        == 404
    )
    assert (
        client.put(
            f"/opportunities/{opp_id}/plan/tasks/study:1?today=2026-12-18",
            headers=headers_b,
            json={"completed": True},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/opportunities/{opp_id}/assessments/preview", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/opportunities/{opp_id}/assessments",
            headers=headers_b,
            json={"force_new": False},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/opportunities/{opp_id}/resume-check",
            headers=headers_b,
            json={"text": "Python and FastAPI experience building backend APIs."},
        ).status_code
        == 404
    )
    assert (
        client.get(f"/opportunities/{opp_id}/suggestions", headers=headers_b).status_code
        == 404
    )
    assert (
        client.get(
            f"/opportunities/{opp_id}/agents?today=2026-12-18", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/opportunities/{opp_id}/agents/runs?today=2026-12-18", headers=headers_b
        ).status_code
        == 404
    )

    # Student B creates own opportunity + agent run, cannot answer Student A's interview question step.
    opp_b = client.post(
        "/opportunities",
        headers=headers_b,
        json={
            "title": "B Job",
            "company_name": "Beta",
            "job_description": "Need FastAPI.",
        },
    ).json()
    run_a = AgentRun(opportunity_id=opp_id, status="completed")
    db_session.add(run_a)
    db_session.flush()
    step_a = AgentStep(
        run_id=run_a.id,
        agent="interview",
        action="ask",
        status="completed",
        output_json={"skill_id": 1, "skill_name": "FastAPI", "question": "Q?"},
    )
    run_b = AgentRun(opportunity_id=opp_b["id"], status="completed")
    db_session.add_all([step_a, run_b])
    db_session.commit()

    cross_step = client.post(
        f"/opportunities/{opp_b['id']}/agents/interview/answers",
        headers=headers_b,
        json={"question_step_id": step_a.id, "answer": "My answer here."},
    )
    assert cross_step.status_code == 404
