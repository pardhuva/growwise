from sqlalchemy import event

from app.models.intelligence import LearningEvidence
from tests.test_requirements import (  # noqa: F401 - `catalog` is a fixture
    _add,
    _login,
    _opportunity,
    _set_skill,
    catalog,
)

RESUME = "Asha\nBuilt a shop with Java, Docker and React.js.\nAlso used Postgres."


def _rows(body: dict) -> dict[str, tuple]:
    return {
        row["skill_name"]: (
            row["in_resume"], row["importance"], row["is_alternative"], row["status"]
        )
        for row in body["skills"]
    }


def test_the_resume_is_compared_with_the_job_and_the_evidence(
    client, db_session, catalog  # noqa: F811
):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Know Java", importance="preferred")
    _add(client, headers, url, "Strong Java", importance="required")
    _add(
        client, headers, url, "Docker or Git", importance="preferred",
        skill_match="any", skill_ids=[catalog["docker"], catalog["git"]],
    )
    _add(client, headers, url, "Know COBOL", skill_ids=[])
    _set_skill(db_session, catalog["java"], score=20.0)
    _set_skill(db_session, catalog["git"], score=90.0)

    response = client.post(
        f"{url}/resume-check", headers=headers, json={"text": RESUME}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    rows = _rows(body)
    assert rows["Java"] == (True, "required", False, "gap")
    assert rows["Docker"] == (True, "preferred", True, "unverified")
    assert rows["Git"] == (False, "preferred", True, "met")
    assert "JavaScript" not in rows  # From "React.js".
    assert body["skills"][0]["skill_name"] == "Java"
    assert body["uncovered_requirements"] == ["Know COBOL"]


def test_nothing_is_written_or_counted_as_evidence(
    client, db_session, catalog, caplog  # noqa: F811
):
    headers = _login(client)
    url = _opportunity(client, headers)
    before = client.get(f"{url}/gap-report", headers=headers).json()
    written = []

    def record(_conn, _cursor, statement, *_args):
        if not statement.lstrip().upper().startswith(("SELECT", "PRAGMA")):
            written.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.post(
            f"{url}/resume-check", headers=headers, json={"text": f"{RESUME} zebra42"}
        )
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert response.status_code == 200
    assert _rows(response.json())["Java"] == (True, None, False, "unverified")
    assert written == []
    assert "zebra42" not in caplog.text
    assert "zebra42" not in response.text
    assert db_session.query(LearningEvidence).count() == 0
    assert client.get(f"{url}/gap-report", headers=headers).json() == before


def test_the_check_needs_a_login_an_own_job_and_a_sensible_size(
    client, catalog  # noqa: F811
):
    headers = _login(client)
    url = _opportunity(client, headers)
    other = _login(client, "ben@example.com")
    client.cookies.clear()
    path = f"{url}/resume-check"
    assert client.post(path, json={"text": RESUME}).status_code == 401
    assert client.post(path, headers=other, json={"text": RESUME}).status_code == 404
    for body in ({"text": "  "}, {"text": "x" * 20_001}, {}, {"text": "x", "file": 1}):
        assert client.post(path, headers=headers, json=body).status_code == 422
    assert client.post(path, headers=headers, json={"text": "x" * 20_000}).status_code == 200
