"""One sentence that asks for many skills never hides or inflates a single one."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import app_settings
from app.services.readiness import Requirement, compute_readiness, count_separately
from app.services.requirement_items import is_choice, split_items
from tests.test_requirements import _add, _login, _opportunity, _set_skill
from tests.test_requirements import catalog  # noqa: F401  (a fixture)
from tests.test_suggestions import _job, _run

NAMES = [
    ("HTTP and REST APIs", 1),
    ("Python", 2),
    ("FastAPI", 3),
    ("Database Fundamentals", 4),
    ("PostgreSQL", 4),
    ("SQLAlchemy", 5),
    ("Caching", 6),
    ("Docker", 7),
    ("Git", 8),
    ("CI/CD", 9),
    ("Django", 10),
]
SIX = (
    "Required skills: HTTP and REST APIs, Python, FastAPI, "
    "Database Fundamentals (PostgreSQL), SQLAlchemy ORM, and Caching"
)


@pytest.mark.parametrize(
    ("text", "items"),
    [
        (
            SIX,
            [
                "HTTP and REST APIs",
                "Python",
                "FastAPI",
                "Database Fundamentals (PostgreSQL)",
                "SQLAlchemy ORM",
                "Caching",
            ],
        ),
        ("Strong Python and FastAPI skills", ["Strong Python", "FastAPI skills"]),
        ("Python, Git & Docker", ["Python", "Git", "Docker"]),
        ("CI/CD, Git and Docker in production", ["CI/CD", "Git", "Docker in production"]),
        ("Python, Docker is a plus.", ["Python", "Docker is a plus"]),
        # A tool without questions is still a requirement of its own.
        ("Python, AWS and Excel", ["Python", "AWS", "Excel"]),
        # Nothing to separate, or not clear where.
        ("Good knowledge of HTTP and REST APIs.", None),
        ("Python, decorators and typing", None),
        ("Communication and teamwork", None),
        # A choice is one requirement.
        ("Python, Django, or FastAPI", None),
        ("One of Python, Docker and Git", None),
        ("Python and Django or FastAPI", ["Python", "Django or FastAPI"]),
    ],
)
def test_a_sentence_is_cut_into_the_things_it_asks_for(text: str, items):
    found = [text[start:end] for start, end in split_items(text, NAMES)]
    assert found == (items or [text])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Django or FastAPI", True),
        ("Python, Django, or FastAPI", True),
        ("Any of Python, Docker and Git", True),
        ("Python and FastAPI", False),
        ("Python, Git, Docker", False),
        ("Python or similar", False),
    ],
)
def test_a_choice_is_recognised(text: str, expected: bool):
    assert is_choice(text, NAMES) is expected


def _requirement(number: int, importance: str = "required", match: str = "all", **skills):
    return Requirement(number, importance, match, {ord(k): v for k, v in skills.items()})


def test_writing_skills_together_never_changes_readiness():
    together = [_requirement(1, a="met", b="unverified", c="gap")]
    apart = [
        _requirement(1, a="met"),
        _requirement(2, b="unverified"),
        _requirement(3, c="gap"),
    ]
    assert count_separately(together) == count_separately(apart)
    assert compute_readiness(count_separately(together)).readiness_percentage == 50.0


def test_a_skill_named_twice_counts_once_and_as_required():
    twice = [
        _requirement(1, "preferred", a="met"),
        _requirement(2, "required", a="met", b="unverified"),
        _requirement(3, "preferred", b="unverified"),
    ]
    assert count_separately(twice) == [("required", "met"), ("required", "unverified")]


def test_one_of_several_counts_as_one():
    choice = [_requirement(1, match="any", a="met", b="gap")]
    assert count_separately(choice) == [("required", "met")]


@pytest.fixture()
def rules(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(app_settings, "REQUIREMENT_SUGGESTIONS", "rules")


def _accept_all(client: TestClient, headers: dict, url: str) -> list[dict]:
    """Add every suggestion unchanged, as a student does."""
    found = _run(client, headers, url)["suggestions"]
    for item in found:
        added = client.post(
            f"{url}/suggestions/{item['id']}/accept",
            headers=headers,
            json={
                "text": item["quote"],
                "kind": item["kind"],
                "importance": item["importance"],
            },
        )
        assert added.status_code == 201, added.text
    return found


@pytest.mark.parametrize(
    "grouped", [True, False], ids=["added in one line by hand", "suggested"]
)
def test_one_verified_skill_of_six_says_nothing_about_the_other_five(
    client: TestClient, db_session: Session, catalog: dict, rules, grouped: bool  # noqa: F811
):
    """The audit's job: it showed 80% verified and 50% ready with five unknowns."""
    headers = _login(client)
    _set_skill(db_session, catalog["python"], score=90)
    if grouped:
        url = _opportunity(client, headers)
        _add(client, headers, url, SIX.removeprefix("Required skills: "))
    else:
        url = _job(client, headers, f"Backend Engineer\n{SIX}")
        assert len(_accept_all(client, headers, url)) == 6

    report = client.get(f"{url}/gap-report", headers=headers).json()
    assert report["required"] == {"met": 1, "gap": 0, "unverified": 5, "unmapped": 0}
    assert report["coverage_percentage"] == 16.7
    assert report["readiness_percentage"] is None
    statuses = {
        skill["skill_name"]: skill["status"]
        for item in report["items"]
        for skill in item["skills"]
    }
    assert statuses.pop("Python") == "met"
    assert set(statuses.values()) == {"unverified"} and len(statuses) == 5


def test_a_weak_skill_leaves_the_others_of_its_sentence_alone(
    client: TestClient, db_session: Session, catalog: dict  # noqa: F811
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["python"], score=90)
    _set_skill(db_session, catalog["docker"], score=20)
    _add(client, headers, url, "Python, Docker and Git")
    report = client.get(f"{url}/gap-report", headers=headers).json()
    assert report["required"] == {"met": 1, "gap": 1, "unverified": 1, "unmapped": 0}


def test_skills_in_separate_sentences_are_separate_requirements(
    client: TestClient, catalog: dict, rules  # noqa: F811
):
    headers = _login(client)
    url = _job(
        client,
        headers,
        "Backend Engineer\nRequirements:\nYou must know Python. You must know Docker.",
    )
    found = _run(client, headers, url)["suggestions"]
    assert [item["quote"] for item in found] == [
        "You must know Python.",
        "You must know Docker.",
    ]


def test_a_skill_that_is_listed_twice_is_suggested_once(
    client: TestClient, catalog: dict, rules  # noqa: F811
):
    headers = _login(client)
    url = _job(
        client,
        headers,
        "Backend Engineer\nRequirements:\n- Python, Docker, and Git\n- Docker and Python",
    )
    found = _run(client, headers, url)["suggestions"]
    assert [item["quote"] for item in found] == ["Python", "Docker", "Git"]


def test_a_responsibility_is_never_met_because_it_mentions_a_technology(
    client: TestClient, db_session: Session, catalog: dict, rules  # noqa: F811
):
    headers = _login(client)
    _set_skill(db_session, catalog["database-fundamentals"], score=95)
    url = _job(
        client,
        headers,
        "Backend Engineer\nResponsibilities:\n- Build and maintain services on PostgreSQL",
    )
    [item] = _accept_all(client, headers, url)
    assert item["kind"] == "responsibility"

    def report() -> dict:
        return client.get(f"{url}/gap-report", headers=headers).json()

    [shown] = report()["items"]
    assert shown["status"] == "unmapped"
    # Still shown, so that the student knows what to study.
    assert [skill["skill_name"] for skill in shown["skills"]] == ["Database Fundamentals"]
    assert report()["coverage_percentage"] == 0.0
    assert report()["readiness_percentage"] is None

    # Saving the form again, with the skills it showed, is not a decision about them.
    edit = f"{url}/requirements/{shown['requirement_id']}"
    body = {
        "text": shown["text"],
        "kind": "responsibility",
        "importance": "preferred",
        "skill_match": "all",
        "skill_ids": [skill["skill_id"] for skill in shown["skills"]],
    }
    assert client.put(edit, headers=headers, json=body).status_code == 200
    assert report()["items"][0]["status"] == "unmapped"


def test_a_choice_in_the_job_post_stays_a_choice(
    client: TestClient, db_session: Session, catalog: dict, rules  # noqa: F811
):
    headers = _login(client)
    _set_skill(db_session, catalog["java"], score=90)
    url = _job(
        client, headers, "Backend Engineer\nRequirements:\n- Experience with Python or Java"
    )
    _accept_all(client, headers, url)
    report = client.get(f"{url}/gap-report", headers=headers).json()
    assert report["items"][0]["skill_match"] == "any"
    assert report["required"] == {"met": 1, "gap": 0, "unverified": 0, "unmapped": 0}
