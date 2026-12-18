from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.catalog import Skill
from app.services.planner import SkillGap, build_plan
from tests.test_requirements import _add, _login, _opportunity, _set_skill
from tests.test_targeted_assessments import _add_skill, _start

TODAY = date(2026, 12, 16)


def _gap(name: str, importance="required", band="developing", score=50.0) -> SkillGap:
    return SkillGap(len(name), name, importance, band, score)


@pytest.fixture()
def catalog(db_session: Session) -> dict[str, int]:
    for name in ("Alpha", "Beta", "Gamma"):
        _add_skill(db_session, name)
    db_session.commit()
    return {skill.slug: skill.id for skill in db_session.query(Skill)}


def _plan(client: TestClient, headers: dict, url: str) -> dict:
    response = client.get(f"{url}/plan?today={TODAY}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _dashboard(client: TestClient, headers: dict) -> dict:
    response = client.get(f"/dashboard?today={TODAY}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _job(client: TestClient, headers: dict, title: str, deadline: str | None) -> int:
    return client.post(
        "/opportunities",
        headers=headers,
        json={
            "title": title,
            "company_name": "Acme",
            "job_description": "Text",
            "application_deadline": deadline,
        },
    ).json()["id"]


# --- Rules -----------------------------------------------------------------


def test_required_and_weakest_skills_come_first():
    plan = build_plan(
        [
            _gap("Preferred", "preferred", "needs_improvement", 5.0),
            _gap("Stronger", score=55.0),
            _gap("Weaker", score=45.0),
        ],
        today=TODAY,
        deadline=None,
        daily_minutes=60,
    )
    assert [step.gap.skill_name for step in plan.steps] == [
        "Weaker",
        "Stronger",
        "Preferred",
    ]
    assert plan.available_minutes is None
    assert all(step.fits for step in plan.steps)


def test_steps_follow_each_other_and_say_what_does_not_fit():
    # 360 minutes each, at 100 a day.
    plan = build_plan(
        [_gap("A"), _gap("Bb")],
        today=TODAY,
        deadline=TODAY + timedelta(days=4),
        daily_minutes=100,
    )
    first, second = plan.steps
    assert (first.starts_on, first.ends_on) == (TODAY, TODAY + timedelta(days=3))
    assert (second.starts_on, second.ends_on) == (
        TODAY + timedelta(days=3),
        TODAY + timedelta(days=7),
    )
    assert (plan.needed_minutes, plan.available_minutes) == (720, 400)
    assert (first.fits, second.fits) == (True, False)


@pytest.mark.parametrize(("days", "available"), [(1, 60), (0, 60), (-1, 0)])
def test_time_around_the_deadline(days: int, available: int):
    plan = build_plan(
        [_gap("A")],
        today=TODAY,
        deadline=TODAY + timedelta(days=days),
        daily_minutes=60,
    )
    assert plan.available_minutes == available
    assert not plan.steps[0].fits


# --- Plan ------------------------------------------------------------------


def test_plan_covers_only_proven_gaps(client, db_session, catalog):
    headers = _login(client)
    url = _opportunity(client, headers)
    assert _plan(client, headers, url)["has_requirements"] is False

    for text, slug in (("Know alpha", "alpha"), ("Know beta", "beta")):
        _add(client, headers, url, text, skill_ids=[catalog[slug]])
    _add(client, headers, url, "Know cobol", skill_ids=[])
    _add(client, headers, url, "Any degree", kind="qualification")
    _set_skill(db_session, catalog["alpha"], score=20.0)

    plan = _plan(client, headers, url)
    assert [step["skill_name"] for step in plan["steps"]] == ["Alpha"]
    assert plan["steps"][0]["topics"] == [
        {"name": "Alpha topic", "needs_revision": False}
    ]
    # Untested is not the same as weak.
    assert plan["skills_to_assess"] == ["Beta"]
    assert plan["can_assess"] is True
    assert plan["uncovered_requirements"] == ["Know cobol"]
    assert (plan["daily_minutes"], plan["uses_default_minutes"]) == (60, True)

    client.post("/profiles/me", headers=headers, json={"daily_study_minutes": 180})
    plan = _plan(client, headers, url)
    assert (plan["daily_minutes"], plan["uses_default_minutes"]) == (180, False)


def test_alternatives_need_only_the_strongest(client, db_session, catalog):
    headers = _login(client)
    url = _opportunity(client, headers)
    either = [catalog["alpha"], catalog["beta"]]
    _add(client, headers, url, "Either", skill_ids=either, skill_match="any")
    _set_skill(db_session, catalog["alpha"], score=20.0)
    # Beta may already be enough, so it is checked before anything is planned.
    plan = _plan(client, headers, url)
    assert (plan["steps"], plan["skills_to_assess"]) == ([], ["Beta"])

    _set_skill(db_session, catalog["beta"], score=55.0)
    plan = _plan(client, headers, url)
    assert [step["skill_name"] for step in plan["steps"]] == ["Beta"]


# --- Application status and dashboard --------------------------------------


def test_application_status_is_separate_from_everything_else(client, catalog):
    headers = _login(client)
    url = _opportunity(client, headers)
    assert client.get(url, headers=headers).json()["application_status"] == "interested"

    def put(value: str, **extra) -> int:
        return client.put(
            f"{url}/application-status",
            headers=extra.get("headers", headers),
            json={"application_status": value},
        ).status_code

    assert put("interview") == 204
    assert put("hired") == 422
    # Editing the job's text keeps it.
    client.put(
        url,
        headers=headers,
        json={"title": "New", "company_name": "Acme", "job_description": "Text"},
    )
    listed = client.get("/opportunities", headers=headers).json()["items"][0]
    assert (listed["title"], listed["application_status"]) == ("New", "interview")

    other = _login(client, "other@example.com")
    assert put("rejected", headers=other) == 404
    assert client.get(f"{url}/plan", headers=other).status_code == 404


def test_dashboard_guides_a_new_student(client, db_session, catalog):
    headers = _login(client)

    def kinds() -> list[str]:
        return [step["kind"] for step in _dashboard(client, headers)["next_steps"]]

    assert kinds() == ["complete_profile", "add_opportunity", "take_first_assessment"]
    client.post("/profiles/me", headers=headers, json={"college": "C"})
    assert kinds() == ["add_opportunity", "take_first_assessment"]

    url = _opportunity(client, headers)
    assert kinds() == ["add_requirements"]
    _add(client, headers, url, "Know alpha", skill_ids=[catalog["alpha"]])
    assert kinds() == ["assess_job"]
    _start(client, headers, url)
    assert kinds() == ["resume_assessment"]


def test_dashboard_follows_the_evidence(client, db_session, catalog):
    headers = _login(client)
    client.post("/profiles/me", headers=headers, json={"college": "C"})
    url = _opportunity(client, headers)
    _add(client, headers, url, "Know alpha", skill_ids=[catalog["alpha"]])
    _set_skill(db_session, catalog["alpha"], score=20.0)
    dashboard = _dashboard(client, headers)
    assert dashboard["skills"] == {
        "demonstrated": 0,
        "needs_work": 1,
        "not_enough_evidence": 0,
    }
    (step,) = dashboard["next_steps"]
    assert (step["kind"], step["detail"]) == ("study_skill", "Alpha")

    # Once the job is met, the only thing left is to apply.
    _add(client, headers, url, "Know beta", skill_ids=[catalog["beta"]])
    _set_skill(db_session, catalog["beta"], score=95.0)
    requirement = client.get(f"{url}/requirements", headers=headers).json()[0]
    client.delete(f"{url}/requirements/{requirement['id']}", headers=headers)
    dashboard = _dashboard(client, headers)
    assert [item["kind"] for item in dashboard["next_steps"]] == ["apply"]
    (job,) = dashboard["opportunities"]
    assert (job["met_count"], job["total_count"]) == (1, 1)
    assert job["readiness_percentage"] == 100

    client.put(
        f"{url}/application-status",
        headers=headers,
        json={"application_status": "applied"},
    )
    assert _dashboard(client, headers)["next_steps"] == []


def test_dashboard_shows_the_most_urgent_open_jobs(client):
    headers = _login(client)
    _job(client, headers, "Passed", "2026-12-01")
    _job(client, headers, "None", None)
    _job(client, headers, "Later", "2027-02-01")
    _job(client, headers, "Soon", "2026-12-20")
    closed = _job(client, headers, "Closed", "2026-12-17")
    client.put(
        f"/opportunities/{closed}/application-status",
        headers=headers,
        json={"application_status": "rejected"},
    )
    dashboard = _dashboard(client, headers)
    titles = [job["title"] for job in dashboard["opportunities"]]
    assert titles == ["Soon", "Later", "None", "Passed"]
    assert dashboard["active_opportunities_count"] == 4
    labels = [step["label"] for step in dashboard["next_steps"]]
    assert labels == [None, "Soon at Acme", "Later at Acme"]

    other = _login(client, "other@example.com")
    assert _dashboard(client, other)["opportunities"] == []
    client.cookies.clear()
    assert client.get("/dashboard").status_code == 401


# --- Advice matches what is really known ------------------------------------


def _only_step(client: TestClient, headers: dict) -> tuple[str, str | None, str]:
    """Return the job's step, what it names, and the job's state."""
    dashboard = _dashboard(client, headers)
    step = next(s for s in dashboard["next_steps"] if s["opportunity_id"])
    return step["kind"], step["detail"], dashboard["opportunities"][0]["state"]


@pytest.mark.parametrize("kind", ["skill", "qualification"])
def test_applying_is_not_advised_when_nothing_could_be_checked(client, catalog, kind):
    """Nothing to study or assess is not the same as being ready."""
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Know COBOL", kind=kind)

    assert _only_step(client, headers) == (
        "check_yourself",
        "Know COBOL",
        "not_fully_covered",
    )


def test_applying_is_not_advised_when_a_skill_cannot_be_verified(
    client, db_session, catalog
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add_skill(db_session, "Empty", questions=0)
    db_session.commit()
    _set_skill(db_session, catalog["alpha"], score=90)
    _add(client, headers, url, "Alpha")
    _add(client, headers, url, "Empty")

    assert _only_step(client, headers) == (
        "check_yourself",
        "Empty",
        "not_enough_evidence",
    )


def test_applying_is_advised_once_everything_checkable_is_met(
    client, db_session, catalog
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["alpha"], score=90)
    _add(client, headers, url, "Alpha")
    assert _only_step(client, headers) == ("apply", None, "verified_ready")

    # A degree can't be judged, so it is named for the student to check.
    _add(client, headers, url, "Degree in CS", kind="qualification")
    assert _only_step(client, headers) == ("apply", "Degree in CS", "verified_ready")

    for text in ("COBOL", "Fortran", "Ada"):
        _add(client, headers, url, text)
    kind, detail, state = _only_step(client, headers)
    assert (kind, state) == ("check_yourself", "not_fully_covered")
    assert detail == "Degree in CS; COBOL; Fortran; and 1 more"


def test_advice_says_when_progress_cannot_be_measured(client, db_session, catalog):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add_skill(db_session, "Empty", questions=0)
    db_session.commit()
    empty = db_session.query(Skill).filter_by(slug="empty").one()
    _set_skill(db_session, empty.id, score=10)
    _set_skill(db_session, catalog["alpha"], score=20)
    _add(client, headers, url, "Alpha")
    _add(client, headers, url, "Empty")

    step = _dashboard(client, headers)["next_steps"][1]
    assert (step["kind"], step["detail"]) == ("study_skill", "Empty")
    assert step["can_measure_again"] is False
    assert {
        s["skill_name"]: s["can_measure_again"]
        for s in _plan(client, headers, url)["steps"]
    } == {"Empty": False, "Alpha": True}


def test_study_plan_task_completion_persists_and_does_not_alter_skill_evidence(
    client, db_session, catalog
):
    from app.models.intelligence import LearningEvidence, StudentSkillState

    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["alpha"], score=40)
    _set_skill(db_session, catalog["beta"], score=45)
    _add(client, headers, url, "Alpha")
    _add(client, headers, url, "Beta")

    initial = _plan(client, headers, url)
    assert initial["completed_tasks_count"] == 0
    assert initial["total_tasks_count"] == 2
    assert initial["progress_percentage"] == 0.0
    first_key = initial["steps"][0]["task_key"]
    assert first_key == f"study:{catalog['alpha']}"

    evidence_before = db_session.query(LearningEvidence).count()
    states_before = {
        s.skill_id: (s.proficiency_score, s.confidence_score)
        for s in db_session.query(StudentSkillState)
    }

    done = client.put(
        f"{url}/plan/tasks/{first_key}?today={TODAY}",
        headers=headers,
        json={"completed": True},
    )
    assert done.status_code == 200, done.text
    payload = done.json()
    assert payload["is_completed"] is True
    assert payload["completed_at"] is not None
    assert payload["completed_tasks_count"] == 1
    assert payload["total_tasks_count"] == 2
    assert payload["progress_percentage"] == 50.0

    # Persisted on refresh and reflected in dashboard prep progress.
    refreshed = _plan(client, headers, url)
    assert refreshed["completed_tasks_count"] == 1
    assert refreshed["steps"][0]["is_completed"] is True
    assert refreshed["steps"][1]["is_completed"] is False

    dash_job = _dashboard(client, headers)["opportunities"][0]
    assert dash_job["completed_tasks_count"] == 1
    assert dash_job["total_tasks_count"] == 2
    assert dash_job["progress_percentage"] == 50.0

    # Completing a study task must not create skill evidence or change proficiency.
    assert db_session.query(LearningEvidence).count() == evidence_before
    states_after = {
        s.skill_id: (s.proficiency_score, s.confidence_score)
        for s in db_session.query(StudentSkillState)
    }
    assert states_after == states_before

    # Undo completion persists as well.
    undone = client.put(
        f"{url}/plan/tasks/{first_key}?today={TODAY}",
        headers=headers,
        json={"completed": False},
    )
    assert undone.status_code == 200, undone.text
    assert undone.json()["is_completed"] is False
    assert undone.json()["completed_tasks_count"] == 0
    assert _plan(client, headers, url)["completed_tasks_count"] == 0


def test_study_plan_task_ownership_and_eligibility(client, db_session, catalog):
    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["alpha"], score=40)
    _add(client, headers, url, "Alpha")

    valid_key = _plan(client, headers, url)["steps"][0]["task_key"]

    # Another user cannot modify this student's plan.
    other = _login(client, "other@example.com")
    forbidden = client.put(
        f"{url}/plan/tasks/{valid_key}",
        headers=other,
        json={"completed": True},
    )
    assert forbidden.status_code == 404

    # Ineligible or fabricated tasks cannot be marked complete.
    invalid = client.put(
        f"{url}/plan/tasks/study:{catalog['gamma']}",
        headers=headers,
        json={"completed": True},
    )
    assert invalid.status_code == 404
