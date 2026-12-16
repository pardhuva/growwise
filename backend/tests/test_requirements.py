from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.seed_assessment_catalog import SKILL_ALIASES, seed_assessment_catalog
from app.models.catalog import Skill
from app.models.intelligence import StudentSkillState
from app.models.requirement import OpportunityRequirement, RequirementSkill
from app.schemas.requirement import RequirementWrite, names_something
from app.services.readiness import compute_readiness, requirement_status, skill_status
from app.services.skill_matching import find_skill_ids, match_skills


@pytest.fixture()
def catalog(db_session: Session) -> dict[str, int]:
    seed_assessment_catalog(db_session)
    return {skill.slug: skill.id for skill in db_session.query(Skill)}


def _login(client: TestClient, email: str = "asha@example.com") -> dict[str, str]:
    password = "StrongPassword123!"
    client.post(
        "/auth/register",
        json={"name": "Student", "email": email, "password": password},
    )
    token = client.post(
        "/auth/login", data={"username": email, "password": password}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _opportunity(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/opportunities",
        headers=headers,
        json={"title": "Engineer", "company_name": "Acme", "job_description": "Text"},
    )
    return f"/opportunities/{response.json()['id']}"


def _add(client: TestClient, headers: dict, url: str, text: str, **fields) -> dict:
    response = client.post(
        f"{url}/requirements", headers=headers, json={"text": text, **fields}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _set_skill(
    db: Session,
    skill_id: int,
    *,
    score: float,
    questions: int = 6,
    age_days: int = 0,
    user_id: int = 1,
) -> None:
    """Give the student a stored skill state without taking assessments."""
    db.add(
        StudentSkillState(
            user_id=user_id,
            skill_id=skill_id,
            proficiency_score=score,
            evidence_count=2,
            graded_questions_count=questions,
            correct_questions_count=round(questions * score / 100),
            evidence_units=questions * 0.8,
            last_assessed_at=datetime.now(timezone.utc) - timedelta(days=age_days),
        )
    )
    db.commit()


# --- Rules -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("band", "expected"),
    [
        ("strong", "met"),
        ("moderate", "met"),
        ("developing", "gap"),
        ("needs_improvement", "gap"),
        ("insufficient_evidence", "unverified"),
        ("untested", "unverified"),
        ("something new", "unverified"),
    ],
)
def test_skill_status_never_treats_missing_evidence_as_a_gap(band, expected):
    assert skill_status(band) == expected


@pytest.mark.parametrize(
    ("statuses", "match_all", "match_any"),
    [
        ([], "unmapped", "unmapped"),
        (["met", "met"], "met", "met"),
        (["met", "gap"], "gap", "met"),
        (["met", "unverified"], "unverified", "met"),
        (["gap", "unverified"], "gap", "unverified"),
        (["gap", "gap"], "gap", "gap"),
    ],
)
def test_requirement_status_combines_skills(statuses, match_all, match_any):
    assert requirement_status(statuses, "all") == match_all
    assert requirement_status(statuses, "any") == match_any


@pytest.mark.parametrize(
    ("requirements", "coverage", "readiness"),
    [
        ([], None, None),
        ([("required", "unverified"), ("required", "unmapped")], 0.0, None),
        ([("required", "met")], 100.0, 100.0),
        ([("required", "gap")], 100.0, 0.0),
        # Required counts double: 2 of 3 verified weight is met.
        ([("required", "met"), ("preferred", "gap")], 100.0, 66.7),
        # Exactly half of the job is verified, which is just enough.
        ([("required", "met"), ("required", "unverified")], 50.0, 100.0),
        # Below half: coverage is shown, readiness is withheld.
        ([("preferred", "met"), ("required", "unmapped")], 33.3, None),
    ],
)
def test_readiness_is_separate_from_coverage(requirements, coverage, readiness):
    result = compute_readiness(requirements)
    assert result.coverage_percentage == coverage
    assert result.readiness_percentage == readiness


# --- Matching skills from text ---------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Strong Python and FastAPI experience", ["python", "fastapi"]),
        ("Knowledge of Postgres", ["database-fundamentals"]),
        ("PostgreSQL, MySQL or any SQL database", ["database-fundamentals"]),
        ("JavaScript, not Java's cousin", ["javascript", "java"]),
        ("JavaScript (ES6)", ["javascript"]),
        ("Frontend with React.js and Vue.js", []),
        ("Node.js services", ["nodejs"]),
        ("Django ORM tuning", ["django-orm"]),
        ("Django apps", ["django-drf"]),
        ("Spring Boot microservices", ["spring-boot", "system-design"]),
        ("Express yourself clearly for the rest of the spring term", []),
        ("Java++ or C++", []),
        ("DSA and problem solving", ["dsa"]),
        ("GitHub Actions or other CI/CD tools", ["ci-cd"]),
        ("Git, Docker and Apache Kafka", ["git", "docker", "message-queues"]),
        ("", []),
    ],
)
def test_matching_finds_whole_names_only(
    db_session: Session, catalog: dict, text: str, expected: list[str]
):
    slugs = {skill_id: slug for slug, skill_id in catalog.items()}
    assert [slugs[i] for i in match_skills(db_session, text)] == expected


def test_matching_treats_names_literally():
    assert find_skill_ids("a c++ (b)", [("c++", 1), ("(b)", 2), (".*", 3)]) == [1, 2]


def test_aliases_are_lower_case_and_belong_to_one_skill():
    aliases = [alias for group in SKILL_ALIASES.values() for alias in group]
    assert len(aliases) == len(set(aliases))
    assert all(alias == alias.lower().strip() for alias in aliases)


def test_seeding_again_adds_no_aliases(db_session: Session, catalog: dict):
    assert seed_assessment_catalog(db_session)["skill_aliases"] == 0


# --- API -------------------------------------------------------------------


def test_skills_can_be_listed_for_linking(client: TestClient, catalog: dict):
    assert client.get("/skills").status_code == 401
    skills = client.get("/skills", headers=_login(client)).json()
    assert {skill["slug"] for skill in skills} == set(catalog)
    assert [s["name"] for s in skills] == sorted(
        (s["name"] for s in skills), key=str.lower
    )


def test_adding_matches_skills_unless_the_student_chooses(
    client: TestClient, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)

    matched = _add(client, headers, url, "  Good Python skills ")
    assert matched["text"] == "Good Python skills"
    assert (matched["kind"], matched["importance"]) == ("skill", "required")
    assert [(s["skill_id"], s["origin"]) for s in matched["skills"]] == [
        (catalog["python"], "alias")
    ]

    chosen = _add(
        client,
        headers,
        url,
        "Python or Java",
        skill_match="any",
        skill_ids=[catalog["java"], catalog["java"]],
    )
    assert chosen["skill_match"] == "any"
    assert [(s["skill_id"], s["origin"]) for s in chosen["skills"]] == [
        (catalog["java"], "student")
    ]

    assert _add(client, headers, url, "Fast Python", skill_ids=[])["skills"] == []
    assert _add(client, headers, url, "Knowledge of COBOL")["skills"] == []

    listed = client.get(f"{url}/requirements", headers=headers).json()
    assert [item["text"] for item in listed] == [
        "Good Python skills",
        "Python or Java",
        "Fast Python",
        "Knowledge of COBOL",
    ]


def test_qualifications_are_never_linked_to_skills(client: TestClient, catalog: dict):
    headers = _login(client)
    url = _opportunity(client, headers)

    saved = _add(client, headers, url, "2 years of Python", kind="qualification")
    assert saved["skills"] == []
    response = client.post(
        f"{url}/requirements",
        headers=headers,
        json={
            "text": "B.Tech",
            "kind": "qualification",
            "skill_ids": [catalog["python"]],
        },
    )
    assert response.status_code == 422


def test_update_replaces_fields_and_links(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    saved = _add(client, headers, url, "Python and FastAPI")
    item_url = f"{url}/requirements/{saved['id']}"

    # Python stays, FastAPI goes and Java is new.
    response = client.put(
        item_url,
        headers=headers,
        json={
            "text": "Python and Java",
            "importance": "preferred",
            "skill_ids": [catalog["java"], catalog["python"]],
        },
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["importance"] == "preferred"
    assert {s["skill_id"] for s in updated["skills"]} == {
        catalog["java"],
        catalog["python"],
    }
    assert {s["origin"] for s in updated["skills"]} == {"student"}
    assert db_session.query(RequirementSkill).count() == 2

    # Saving the same text again is not a duplicate of itself.
    assert (
        client.put(item_url, headers=headers, json={"text": "Python and Java"})
    ).status_code == 200


def test_duplicates_are_rejected(client: TestClient, catalog: dict):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Python skills")
    other = _add(client, headers, url, "Java skills")

    again = client.post(
        f"{url}/requirements", headers=headers, json={"text": " PYTHON   skills"}
    )
    renamed = client.put(
        f"{url}/requirements/{other['id']}",
        headers=headers,
        json={"text": "python skills"},
    )
    assert (again.status_code, renamed.status_code) == (409, 409)
    # The same requirement may appear in a different job.
    _add(client, headers, _opportunity(client, headers), "Python skills")


def test_number_of_requirements_is_limited(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    opportunity_id = int(url.split("/")[-1])
    db_session.add_all(
        OpportunityRequirement(
            opportunity_id=opportunity_id,
            kind="skill",
            importance="required",
            text=f"Item {n}",
        )
        for n in range(100)
    )
    db_session.commit()
    response = client.post(
        f"{url}/requirements", headers=headers, json={"text": "One more"}
    )
    assert response.status_code == 422
    assert "at most 100" in response.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"text": " "},
        {"text": "x" * 301},
        {"text": "ok", "kind": "other"},
        {"text": "ok", "importance": "critical"},
        {"text": "ok", "skill_match": "some"},
        {"text": "ok", "skill_ids": [0]},
        {"text": "ok", "skill_ids": [999999]},
        {"text": "ok", "skill_ids": [10**12]},
        {"text": "ok", "skill_ids": list(range(1, 12))},
    ],
)
def test_invalid_requirements_are_rejected(
    client: TestClient, db_session: Session, catalog: dict, body: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    response = client.post(f"{url}/requirements", headers=headers, json=body)
    assert response.status_code == 422
    assert db_session.query(OpportunityRequirement).count() == 0


@pytest.mark.parametrize(
    "text",
    ["must.", "MUST", "Required", "is a plus.", "- preferred", "nice to have",
     "Required skills:", "knowledge of", "!!!", "👍"],
)  # fmt: skip
def test_text_that_names_nothing_is_refused(
    client: TestClient, db_session: Session, text: str
):
    headers = _login(client)
    url = _opportunity(client, headers)
    response = client.post(f"{url}/requirements", headers=headers, json={"text": text})
    assert response.status_code == 422
    (error,) = response.json()["detail"]
    assert error["msg"].startswith("Say what the job asks for")
    assert db_session.query(OpportunityRequirement).count() == 0


def test_short_skills_are_accepted(db_session: Session, catalog: dict):
    names = [skill.name for skill in db_session.query(Skill)]
    names += [alias for aliases in SKILL_ALIASES.values() for alias in aliases]
    names += ["C", "R", "Go", "C++", "C#", ".NET", "Git", "AI", "must know Git", "बैकएंड"]
    assert len(names) > 100
    for name in names:
        assert RequirementWrite(text=name).text == name


def test_a_requirement_saved_before_the_check_still_works(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    old = OpportunityRequirement(
        opportunity_id=int(url.split("/")[-1]),
        kind="skill", importance="required", text="must.",
    )  # fmt: skip
    db_session.add(old)
    db_session.commit()
    item_url = f"{url}/requirements/{old.id}"

    assert not names_something(old.text)
    assert client.get(f"{url}/requirements", headers=headers).json()[0]["text"] == "must."
    report = client.get(f"{url}/gap-report", headers=headers).json()
    assert report["items"][0]["text"] == "must."
    assert client.put(item_url, headers=headers, json={"text": "must"}).status_code == 422
    fixed = client.put(item_url, headers=headers, json={"text": "Git is a must"})
    assert fixed.status_code == 200
    assert client.delete(item_url, headers=headers).status_code == 204


def test_linking_a_skill_never_changes_importance(client: TestClient, catalog: dict):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Experience in DSA")
    java = _add(client, headers, url, "C / C++ or Java", importance="preferred")
    assert [skill["skill_id"] for skill in java["skills"]] == [catalog["java"]]

    def importance() -> dict[str, str]:
        items = client.get(f"{url}/gap-report", headers=headers).json()["items"]
        return {item["text"]: item["importance"] for item in items}

    expected = {"Experience in DSA": "required", "C / C++ or Java": "preferred"}
    assert importance() == expected
    client.put(
        f"{url}/requirements/{java['id']}",
        headers=headers,
        json={
            "text": java["text"],
            "importance": "preferred",
            "skill_ids": [catalog["java"], catalog["python"]],
        },
    )
    assert importance() == expected
    preview = client.get(f"{url}/assessments/preview", headers=headers).json()
    assert {skill["skill_id"]: skill["importance"] for skill in preview["skills"]} == {
        catalog["dsa"]: "required",
        catalog["java"]: "preferred",
        catalog["python"]: "preferred",
    }


def test_requirements_are_private(client: TestClient, catalog: dict):
    asha = _login(client)
    ravi = _login(client, "ravi@example.com")
    url = _opportunity(client, asha)
    saved = _add(client, asha, url, "Python skills")
    item = f"{url}/requirements/{saved['id']}"
    ravis_own = _opportunity(client, ravi)
    body = {"text": "Changed"}

    for method, path in [
        ("GET", f"{url}/requirements"),
        ("POST", f"{url}/requirements"),
        ("PUT", item),
        ("DELETE", item),
        ("GET", f"{url}/gap-report"),
        # A real requirement id reached through his own opportunity.
        ("PUT", f"{ravis_own}/requirements/{saved['id']}"),
        ("DELETE", f"{ravis_own}/requirements/{saved['id']}"),
    ]:
        payload = body if method in {"POST", "PUT"} else None
        assert (
            client.request(method, path, headers=ravi, json=payload).status_code == 404
        ), (method, path)
        assert client.request(method, path, json=payload).status_code == 401

    assert client.get(f"{url}/requirements", headers=asha).json() == [saved]


def test_deleting_removes_links_but_not_skills(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    first = _add(client, headers, url, "Python skills")
    _add(client, headers, url, "Java skills")

    item = f"{url}/requirements/{first['id']}"
    assert client.delete(item, headers=headers).status_code == 204
    assert client.delete(item, headers=headers).status_code == 404
    assert db_session.query(RequirementSkill).count() == 1

    assert client.delete(url, headers=headers).status_code == 204
    assert db_session.query(OpportunityRequirement).count() == 0
    assert db_session.query(RequirementSkill).count() == 0
    assert db_session.query(Skill).count() == len(catalog)


def test_gap_report_separates_every_status(
    client: TestClient, db_session: Session, catalog: dict
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _set_skill(db_session, catalog["python"], score=90)
    _set_skill(db_session, catalog["java"], score=30)
    # One question is not enough evidence, whatever the score.
    _set_skill(db_session, catalog["caching"], score=0, questions=1)

    for text, extra in [
        ("Python", {}),
        ("Java", {"importance": "preferred"}),
        ("Caching", {}),
        ("COBOL", {"importance": "preferred"}),
        ("B.Tech degree", {"kind": "qualification"}),
    ]:
        _add(client, headers, url, text, **extra)

    report = client.get(f"{url}/gap-report", headers=headers).json()

    assert [item["status"] for item in report["items"]] == [
        "met",
        "gap",
        "unverified",
        "unmapped",
        "unmapped",
    ]
    assert [item["counts_towards_readiness"] for item in report["items"]] == [
        True,
        True,
        True,
        True,
        False,
    ]
    assert report["required"] == {"met": 1, "gap": 0, "unverified": 1, "unmapped": 0}
    assert report["preferred"] == {"met": 0, "gap": 1, "unverified": 0, "unmapped": 1}
    # Verified weight 2 + 1 of a total of 6.
    assert report["coverage_percentage"] == 50.0
    assert report["readiness_percentage"] == 66.7

    caching = report["items"][2]["skills"][0]
    assert caching["proficiency_score"] is None
    assert caching["proficiency_band"] == "insufficient_evidence"


def test_gap_report_without_requirements_makes_no_claim(client: TestClient):
    headers = _login(client)
    report = client.get(
        f"{_opportunity(client, headers)}/gap-report", headers=headers
    ).json()
    assert report["items"] == []
    assert report["coverage_percentage"] is None
    assert report["readiness_percentage"] is None


def test_gap_report_follows_the_global_profile_of_its_own_student(
    client: TestClient, db_session: Session, catalog: dict
):
    asha = _login(client)
    ravi = _login(client, "ravi@example.com")
    first, second = _opportunity(client, asha), _opportunity(client, asha)
    ravis = _opportunity(client, ravi)
    for headers, url in [(asha, first), (asha, second), (ravi, ravis)]:
        _add(client, headers, url, "Python")

    def status(headers: dict, url: str) -> str:
        return client.get(f"{url}/gap-report", headers=headers).json()["items"][0][
            "status"
        ]

    assert status(asha, first) == "unverified"
    _set_skill(db_session, catalog["python"], score=90, age_days=60)

    # One piece of evidence updates both of Asha's jobs, and nobody else's.
    assert (status(asha, first), status(asha, second)) == ("met", "met")
    assert status(ravi, ravis) == "unverified"
    # Old evidence still counts, but is labelled as old.
    skill = client.get(f"{first}/gap-report", headers=asha).json()["items"][0]["skills"]
    assert skill[0]["freshness_status"] == "stale"
