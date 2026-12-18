import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import Base
from app.models.opportunity import Opportunity

DESCRIPTION = "We need:\n\n- Python\n- PostgreSQL\n"


def _login(client: TestClient, email: str = "asha@example.com") -> dict[str, str]:
    password = "StrongPassword123!"
    registered = client.post(
        "/auth/register",
        json={"name": "Student", "email": email, "password": password},
    )
    assert registered.status_code == 201
    login = client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _payload(**overrides) -> dict:
    return {
        "title": "Backend Engineer",
        "company_name": "Acme",
        "job_description": DESCRIPTION,
        "application_deadline": "2027-01-31",
        "job_url": "https://example.com/jobs/1?ref=a",
    } | overrides


def _create(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    response = client.post("/opportunities", headers=headers, json=_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/opportunities"),
        ("GET", "/opportunities"),
        ("GET", "/opportunities/1"),
        ("PUT", "/opportunities/1"),
        ("DELETE", "/opportunities/1"),
    ],
)
def test_every_endpoint_requires_login(client: TestClient, method: str, path: str):
    assert client.request(method, path).status_code == 401


def test_create_then_read_back(client: TestClient):
    headers = _login(client)
    created = _create(client, headers)

    assert created["title"] == "Backend Engineer"
    assert created["company_name"] == "Acme"
    assert created["job_description"] == DESCRIPTION
    assert created["application_deadline"] == "2027-01-31"
    assert created["job_url"] == "https://example.com/jobs/1?ref=a"
    assert created["created_at"] and created["updated_at"]

    fetched = client.get(f"/opportunities/{created['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["job_description"] == DESCRIPTION


def test_optional_details_can_be_omitted_or_blank(client: TestClient):
    headers = _login(client)
    minimal = {
        "title": "Intern",
        "company_name": "Globex",
        "job_description": "Anything",
    }
    blank = minimal | {"application_deadline": "", "job_url": "  "}

    for body in (minimal, blank):
        response = client.post("/opportunities", headers=headers, json=body)
        assert response.status_code == 201, response.text
        assert response.json()["application_deadline"] is None
        assert response.json()["job_url"] is None


def test_owner_in_the_body_is_ignored(client: TestClient):
    asha = _login(client)
    ravi = _login(client, "ravi@example.com")
    ravi_id = client.get("/auth/me", headers=ravi).json()["id"]

    created = _create(client, asha, user_id=ravi_id)

    assert client.get("/opportunities", headers=ravi).json()["total"] == 0
    assert (
        client.get(f"/opportunities/{created['id']}", headers=asha).status_code == 200
    )


def test_update_replaces_every_editable_field(client: TestClient):
    headers = _login(client)
    created = _create(client, headers)

    response = client.put(
        f"/opportunities/{created['id']}",
        headers=headers,
        json={
            "title": "Platform Engineer",
            "company_name": "Initech",
            "job_description": "New text",
        },
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == created["id"]
    assert updated["title"] == "Platform Engineer"
    assert updated["company_name"] == "Initech"
    assert updated["job_description"] == "New text"
    assert updated["application_deadline"] is None
    assert updated["job_url"] is None
    assert updated["created_at"] == created["created_at"]


def test_invalid_update_changes_nothing(client: TestClient):
    headers = _login(client)
    created = _create(client, headers)
    url = f"/opportunities/{created['id']}"

    assert client.put(url, headers=headers, json=_payload(title=" ")).status_code == 422
    assert client.get(url, headers=headers).json() == created


def test_delete_removes_only_that_opportunity(client: TestClient):
    headers = _login(client)
    first = _create(client, headers)
    second = _create(client, headers)
    url = f"/opportunities/{first['id']}"

    response = client.delete(url, headers=headers)
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(url, headers=headers).status_code == 404
    assert client.delete(url, headers=headers).status_code == 404
    items = client.get("/opportunities", headers=headers).json()["items"]
    assert [item["id"] for item in items] == [second["id"]]


def test_another_students_opportunity_looks_missing(client: TestClient):
    asha = _login(client)
    ravi = _login(client, "ravi@example.com")
    created = _create(client, asha)
    url = f"/opportunities/{created['id']}"

    responses = [
        client.get(url, headers=ravi),
        client.put(url, headers=ravi, json=_payload(title="Taken over")),
        client.delete(url, headers=ravi),
    ]
    missing = client.get("/opportunities/999999", headers=ravi)

    for response in responses:
        assert response.status_code == 404
        # Identical to a missing id, so ids cannot be probed.
        assert response.json() == missing.json()
    assert client.get("/opportunities", headers=ravi).json()["items"] == []
    assert client.get(url, headers=asha).json() == created


def test_list_is_newest_first_without_descriptions(client: TestClient):
    headers = _login(client)
    ids = [_create(client, headers, title=f"Job {n}")["id"] for n in range(3)]

    body = client.get("/opportunities", headers=headers).json()

    assert [item["id"] for item in body["items"]] == ids[::-1]
    assert all("job_description" not in item for item in body["items"])
    assert (body["total"], body["limit"], body["offset"]) == (3, 20, 0)


def test_list_pages_cover_everything_once(client: TestClient):
    headers = _login(client)
    ids = [_create(client, headers)["id"] for _ in range(5)]

    seen = []
    for offset in (0, 2, 4, 6):
        page = client.get(
            "/opportunities", headers=headers, params={"limit": 2, "offset": offset}
        ).json()
        assert page["total"] == 5
        seen.append([item["id"] for item in page["items"]])

    assert [len(page) for page in seen] == [2, 2, 1, 0]
    assert sum(seen, []) == ids[::-1]


def test_list_order_is_stable_when_timestamps_match(
    client: TestClient, db_session: Session
):
    headers = _login(client)
    ids = [_create(client, headers)["id"] for _ in range(4)]
    db_session.execute(
        text("UPDATE opportunities SET created_at = '2026-01-01 00:00:00'")
    )
    db_session.commit()

    items = client.get("/opportunities", headers=headers).json()["items"]
    assert [item["id"] for item in items] == ids[::-1]


def test_list_defaults_to_twenty(client: TestClient):
    headers = _login(client)
    for _ in range(21):
        _create(client, headers)

    body = client.get("/opportunities", headers=headers).json()
    assert len(body["items"]) == 20
    assert body["total"] == 21


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": 10**30}, {"limit": "x"}],
)
def test_list_rejects_out_of_range_paging(client: TestClient, params: dict):
    headers = _login(client)
    response = client.get("/opportunities", headers=headers, params=params)
    assert response.status_code == 422


@pytest.mark.parametrize("bad_id", ["0", "-1", "abc", str(10**30), str(2**31)])
def test_impossible_ids_are_rejected_cleanly(client: TestClient, bad_id: str):
    headers = _login(client)
    assert client.get(f"/opportunities/{bad_id}", headers=headers).status_code == 422


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": ""},
        {"title": "   "},
        {"title": None},
        {"title": "x" * 201},
        {"company_name": "\t"},
        {"company_name": "x" * 201},
        {"job_description": " \n "},
        {"job_description": "\u0000"},
        {"job_description": "x" * 20_001},
        {"job_description": 5},
        {"application_deadline": "31/01/2027"},
        {"application_deadline": "2027-02-30"},
        {"job_url": "javascript:alert(1)"},
        {"job_url": " JavaScript:alert(1)"},
        {"job_url": "java\nscript:alert(1)"},
        {"job_url": "data:text/html,x"},
        {"job_url": "ftp://example.com/job"},
        {"job_url": "example.com/job"},
        {"job_url": "https://"},
        {"job_url": "https://example.com/" + "x" * 2048},
        {"job_url": "https://example.com/" + "é" * 1000},
    ],
)
def test_invalid_input_is_rejected(
    client: TestClient, db_session: Session, overrides: dict
):
    headers = _login(client)
    response = client.post(
        "/opportunities", headers=headers, json=_payload(**overrides)
    )
    assert response.status_code == 422
    assert db_session.query(Opportunity).count() == 0


@pytest.mark.parametrize("field", ["title", "company_name", "job_description"])
def test_required_fields_cannot_be_left_out(client: TestClient, field: str):
    headers = _login(client)
    body = _payload()
    del body[field]
    assert client.post("/opportunities", headers=headers, json=body).status_code == 422


def test_limits_are_inclusive_and_names_are_trimmed(client: TestClient):
    headers = _login(client)
    created = _create(
        client,
        headers,
        title=f"  {'t' * 200}  ",
        company_name=" Acme ",
        job_description="d" * 20_000,
    )
    assert created["title"] == "t" * 200
    assert created["company_name"] == "Acme"
    assert len(created["job_description"]) == 20_000


def test_description_keeps_its_formatting(client: TestClient):
    headers = _login(client)
    source = "  Role\r\n\r\n\t• Python — अनुभव 🚀\n<script>alert(1)</script>\n"
    assert _create(client, headers, job_description=source)["job_description"] == source


def test_characters_postgresql_cannot_store_are_handled(client: TestClient):
    headers = _login(client)
    created = _create(
        client,
        headers,
        title="Back\u0000end",
        company_name="Ac\u0000me",
        job_description="Py\u0000thon",
    )
    assert created["title"] == "Backend"
    assert created["company_name"] == "Acme"
    assert created["job_description"] == "Python"

    # Half of an emoji: valid JSON, but not storable text.
    response = client.post(
        "/opportunities",
        headers=headers | {"Content-Type": "application/json"},
        content=json.dumps(_payload(job_description="Python \ud83d")),
    )
    assert response.status_code == 201
    assert response.json()["job_description"] == "Python ?"


def test_past_deadline_is_allowed(client: TestClient):
    headers = _login(client)
    created = _create(client, headers, application_deadline="2020-01-01")
    assert created["application_deadline"] == "2020-01-01"


def test_opportunities_never_touch_other_tables(
    client: TestClient, db_session: Session
):
    headers = _login(client)
    client.post("/profiles/me", headers=headers, json={"career_goal": "Backend"})

    def snapshot() -> dict:
        return {
            table.name: db_session.execute(table.select()).all()
            for table in Base.metadata.sorted_tables
            if table.name != "opportunities"
        }

    before = snapshot()
    created = _create(client, headers)
    url = f"/opportunities/{created['id']}"
    assert client.put(url, headers=headers, json=_payload(title="New")).status_code == 200
    assert client.delete(url, headers=headers).status_code == 204
    assert snapshot() == before


@pytest.mark.parametrize("bad_jd", ["123456", "!@#$%^&*()", "--- ---"])
def test_rejects_numbers_or_symbols_only_job_description(client: TestClient, bad_jd: str):
    headers = _login(client)
    res = client.post(
        "/opportunities",
        headers=headers,
        json=_payload(job_description=bad_jd),
    )
    assert res.status_code == 422
