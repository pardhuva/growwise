"""Suggested requirements: off by default, traceable, and never saved unasked."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import app_settings, llm_settings
from app.db.seed_assessment_catalog import seed_assessment_catalog
from app.main import app
from app.models.requirement import OpportunityRequirement
from app.models.suggestion import RequirementSuggestion, SuggestionRun
from app.services import suggestion_service
from app.services.llm_service import LLMService, build_local_llm_service
from app.services.ollama_client import LLMUnavailableError
from tests.test_extraction import LINUX, TEAM_PLAYER, FakeProvider, _answer
from tests.test_requirements import _login

# "Friendly people wanted" has no heading, so the rules cannot judge it.
POST = """Backend Intern 🚀
Friendly people wanted
Requirements:
- Python and Git
- Docker
Nice to have:
- Java"""


@pytest.fixture()
def enable(monkeypatch: pytest.MonkeyPatch):
    """Switch suggestions on, with a fake model giving the queued answers."""

    def switch_on(method: str = "rules", *replies) -> FakeProvider:
        monkeypatch.setattr(app_settings, "REQUIREMENT_SUGGESTIONS", method)
        provider = FakeProvider(*replies)
        app.dependency_overrides[build_local_llm_service] = lambda: LLMService(
            primary_provider=provider
        )
        return provider

    return switch_on


def _job(client: TestClient, headers: dict, text: str = POST) -> str:
    response = client.post(
        "/opportunities",
        headers=headers,
        json={"title": "Intern", "company_name": "Acme", "job_description": text},
    )
    return f"/opportunities/{response.json()['id']}"


def _run(client: TestClient, headers: dict, url: str) -> dict:
    """Start a run. The test client finishes background work before returning."""
    started = client.post(f"{url}/suggestions", headers=headers)
    assert started.status_code == 202, started.text
    assert started.json()["status"] == "running"
    return client.get(f"{url}/suggestions", headers=headers).json()["run"]


def test_nothing_is_offered_while_switched_off(client: TestClient, db_session: Session):
    headers = _login(client)
    url = _job(client, headers)
    assert client.get(f"{url}/suggestions", headers=headers).json() == {
        "is_enabled": False,
        "run": None,
    }
    assert client.post(f"{url}/suggestions", headers=headers).status_code == 403
    for action in ("accept", "dismiss"):
        response = client.post(
            f"{url}/suggestions/1/{action}", headers=headers, json={"text": "Java"}
        )
        assert response.status_code == 403
    assert db_session.query(SuggestionRun).count() == 0


def test_nothing_runs_until_the_student_asks(client: TestClient, enable):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    assert client.get(f"{url}/suggestions", headers=headers).json() == {
        "is_enabled": True,
        "run": None,
    }


def test_suggestions_quote_the_source_and_save_no_requirement(
    client: TestClient, db_session: Session, enable
):
    provider = enable("rules")
    headers = _login(client)
    url = _job(client, headers)
    run = _run(client, headers, url)

    assert (run["status"], run["method"], run["is_outdated"]) == (
        "completed",
        "rules",
        False,
    )
    assert run["unchecked_lines"] == 1
    assert provider.prompts == []
    assert [(s["quote"], s["importance"]) for s in run["suggestions"]] == [
        ("Python and Git", "required"),
        ("Docker", "required"),
        ("Java", "preferred"),
    ]
    for item in run["suggestions"]:
        source = run["source_text"][item["source_start"] : item["source_end"]]
        assert source == item["quote"]
        assert (item["decision"], item["requirement_id"]) == ("pending", None)
        assert item["found_by"] == "rule"

    assert db_session.query(OpportunityRequirement).count() == 0
    report = client.get(f"{url}/gap-report", headers=headers).json()
    assert report["items"] == [] and report["coverage_percentage"] is None


def test_the_model_judges_only_what_the_rules_cannot(client: TestClient, enable):
    provider = enable("rules_and_ai", _answer("responsibility"))
    headers = _login(client)
    run = _run(client, headers, _job(client, headers))
    (prompt,) = provider.prompts
    assert "Friendly people wanted" in prompt and "Docker" not in prompt
    assert run["unchecked_lines"] == 0
    assert {s["quote"]: s["found_by"] for s in run["suggestions"]} == {
        "Friendly people wanted": "ai",
        "Python and Git": "rule",
        "Docker": "rule",
        "Java": "rule",
    }


def test_rules_still_help_when_the_model_is_down(client: TestClient, enable):
    enable("rules_and_ai", LLMUnavailableError("down"))
    headers = _login(client)
    run = _run(client, headers, _job(client, headers))
    assert run["status"] == "completed"
    assert len(run["suggestions"]) == 3
    assert run["unchecked_lines"] == 1


def test_job_text_never_goes_to_an_external_service(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(llm_settings, "LLM_PROVIDER", "openai_compatible")
    service = build_local_llm_service()
    assert service.primary_provider.provider_name == "ollama"
    assert service.fallback_provider is None


def test_accepting_saves_what_the_student_confirmed(
    client: TestClient, db_session: Session, enable
):
    seed_assessment_catalog(db_session)
    enable()
    headers = _login(client)
    url = _job(client, headers)
    python, git, docker, java = _run(client, headers, url)["suggestions"]

    # Edited before saving. The quote stays as it was in the job description.
    saved = client.post(
        f"{url}/suggestions/{git['id']}/accept",
        headers=headers,
        json={"text": "Comfortable with Git", "importance": "preferred"},
    )
    assert saved.status_code == 201
    assert saved.json()["text"] == "Comfortable with Git"
    assert [skill["skill_name"] for skill in saved.json()["skills"]] == ["Git"]

    dismiss = f"{url}/suggestions/{java['id']}/dismiss"
    assert client.post(dismiss, headers=headers).status_code == 204

    run = client.get(f"{url}/suggestions", headers=headers).json()["run"]
    assert [(s["quote"], s["decision"]) for s in run["suggestions"]] == [
        ("Python", "pending"),
        ("Git", "added"),
        ("Docker", "pending"),
        ("Java", "dismissed"),
    ]
    assert run["suggestions"][1]["requirement_id"] == saved.json()["id"]
    assert python["importance"] == git["importance"] == "required"
    requirements = client.get(f"{url}/requirements", headers=headers).json()
    assert [item["text"] for item in requirements] == ["Comfortable with Git"]

    again = client.post(
        f"{url}/suggestions/{git['id']}/accept", headers=headers, json={"text": "Other"}
    )
    assert again.status_code == 409
    undo = client.post(f"{url}/suggestions/{git['id']}/dismiss", headers=headers)
    assert undo.status_code == 409

    # A dismissed one can still be added, and so can one that was removed.
    for item in (java, git):
        if item is git:
            client.delete(
                f"{url}/requirements/{saved.json()['id']}", headers=headers
            )
            db_session.expire_all()
        accepted = client.post(
            f"{url}/suggestions/{item['id']}/accept",
            headers=headers,
            json={"text": item["quote"]},
        )
        assert accepted.status_code == 201, accepted.text


def test_a_wrapped_post_gives_whole_requirements_with_their_importance(
    client: TestClient, db_session: Session, enable
):
    """From the job post to the gap report, with the text that went wrong."""
    seed_assessment_catalog(db_session)
    enable()
    headers = _login(client)
    url = _job(
        client,
        headers,
        f"System Engineer\n{LINUX}• Knowledge of C++ or Java is a plus.\n{TEAM_PLAYER}",
    )
    run = _run(client, headers, url)
    expected = [
        ("Knowledge of Linux kernel is a plus.", "preferred"),
        ("Knowledge of C++ or Java is a plus.", "preferred"),
        (TEAM_PLAYER[2:].replace("\n", " "), "required"),
    ]
    assert [(s["quote"], s["importance"]) for s in run["suggestions"]] == expected
    linux = run["suggestions"][0]
    assert run["source_text"][linux["source_start"] : linux["source_end"]] == (
        "Knowledge of Linux\n   kernel is a plus."
    )

    for item in run["suggestions"]:
        # Only the text is sent, so the rest must come from the suggestion.
        saved = client.post(
            f"{url}/suggestions/{item['id']}/accept",
            headers=headers,
            json={"text": item["quote"]},
        )
        assert saved.status_code == 201
    report = client.get(f"{url}/gap-report", headers=headers).json()
    assert [(i["text"], i["importance"]) for i in report["items"]] == expected
    assert [s["skill_name"] for s in report["items"][1]["skills"]] == ["Java"]
    assert _run(client, headers, url)["suggestions"] == []


def test_the_student_can_still_change_kind_and_importance(client: TestClient, enable):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    java = _run(client, headers, url)["suggestions"][2]
    saved = client.post(
        f"{url}/suggestions/{java['id']}/accept",
        headers=headers,
        json={"text": "Java", "kind": "responsibility", "importance": "required"},
    ).json()
    assert java["importance"] == "preferred"
    assert (saved["kind"], saved["importance"]) == ("responsibility", "required")


def test_a_refused_requirement_leaves_the_suggestion_open(
    client: TestClient, db_session: Session, enable
):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    suggestion = _run(client, headers, url)["suggestions"][1]
    client.post(f"{url}/requirements", headers=headers, json={"text": "docker"})
    accept = f"{url}/suggestions/{suggestion['id']}/accept"
    assert client.post(accept, headers=headers, json={"text": "Docker"}).status_code == 409
    assert client.post(accept, headers=headers, json={"text": "x" * 301}).status_code == 422
    assert client.post(accept, headers=headers, json={"text": "must."}).status_code == 422
    db_session.rollback()
    assert db_session.get(RequirementSuggestion, suggestion["id"]).decision == "pending"


def test_a_new_run_keeps_the_old_source_and_skips_what_was_added(
    client: TestClient, enable
):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    first = _run(client, headers, url)
    client.post(
        f"{url}/suggestions/{first['suggestions'][0]['id']}/accept",
        headers=headers,
        json={"text": "Reworded by the student"},
    )
    client.put(
        url,
        headers=headers,
        json={
            "title": "Intern",
            "company_name": "Acme",
            "job_description": POST + "\n- Kubernetes\n- docker\n- Docker",
        },
    )
    kept = client.get(f"{url}/suggestions", headers=headers).json()["run"]
    assert (kept["is_outdated"], kept["source_text"]) == (True, POST)

    second = _run(client, headers, url)
    assert second["is_outdated"] is False
    assert [s["quote"] for s in second["suggestions"]] == ["Docker", "Java", "Kubernetes"]


def test_other_students_cannot_see_or_change_suggestions(client: TestClient, enable):
    enable()
    owner = _login(client)
    url = _job(client, owner)
    suggestion = _run(client, owner, url)["suggestions"][0]
    stranger = _login(client, "ravi@example.com")
    own_url = _job(client, stranger)

    assert client.get(f"{url}/suggestions", headers=stranger).status_code == 404
    assert client.post(f"{url}/suggestions", headers=stranger).status_code == 404
    # Their own job with someone else's suggestion must not work either.
    for base in (url, own_url):
        for action in ("accept", "dismiss"):
            response = client.post(
                f"{base}/suggestions/{suggestion['id']}/{action}",
                headers=stranger,
                json={"text": "Java"},
            )
            assert response.status_code == 404


def test_one_run_at_a_time_and_a_limited_number(
    client: TestClient, db_session: Session, enable
):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    for _ in range(10):
        _run(client, headers, url)
    refused = client.post(f"{url}/suggestions", headers=headers)
    assert refused.status_code == 429

    db_session.query(SuggestionRun).update({"status": "running"})
    db_session.commit()
    busy = client.post(f"{url}/suggestions", headers=headers)
    assert busy.status_code == 409


def test_a_failed_run_is_recorded_without_the_students_text(
    client: TestClient, enable, monkeypatch: pytest.MonkeyPatch, caplog
):
    enable()

    def fail(*_args):
        raise RuntimeError("secret job text")

    monkeypatch.setattr(suggestion_service, "_find_labels", fail)
    monkeypatch.setattr(logging.getLogger("growwise"), "propagate", True)
    headers = _login(client)
    run = _run(client, headers, _job(client, headers))
    assert (run["status"], run["suggestions"]) == ("failed", [])
    assert "A suggestion run failed" in caplog.text
    assert "secret job text" not in caplog.text


def test_a_run_cut_off_by_a_restart_can_be_repeated(
    client: TestClient, db_session: Session, enable
):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    run_id = _run(client, headers, url)["id"]
    db_session.query(SuggestionRun).update({"status": "running"})
    db_session.commit()

    suggestion_service.fail_interrupted_runs(db_session)
    open_session = sessionmaker(bind=db_session.get_bind(), autoflush=False)
    # The old work finishing late must not bring the run back.
    suggestion_service.perform_run(run_id, open_session, llm=None)
    db_session.expire_all()
    assert db_session.get(SuggestionRun, run_id).status == "failed"
    assert _run(client, headers, url)["status"] == "completed"


def test_deleting_the_job_deletes_its_suggestions(
    client: TestClient, db_session: Session, enable
):
    enable()
    headers = _login(client)
    url = _job(client, headers)
    run_id = _run(client, headers, url)["id"]
    assert client.delete(url, headers=headers).status_code == 204
    assert db_session.query(SuggestionRun).count() == 0
    assert db_session.query(RequirementSuggestion).count() == 0
    # Work that finishes after the job is gone has nothing to do.
    open_session = sessionmaker(bind=db_session.get_bind(), autoflush=False)
    suggestion_service.perform_run(run_id, open_session, llm=None)
