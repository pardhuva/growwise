from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.seed_assessment_catalog import seed_assessment_catalog


def _auth_headers(client: TestClient, email: str = "student@example.com") -> dict[str, str]:
    reg = client.post(
        "/auth/register",
        json={"name": "Student", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/auth/login",
        data={"username": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_catalog_endpoints_require_authentication(client: TestClient):
    assert client.get("/career-fields").status_code == 401
    assert client.get("/career-fields/1/technology-paths").status_code == 401
    assert client.get("/technology-paths/1/skills").status_code == 401


def test_catalog_hierarchy_and_skill_reuse(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _auth_headers(client)

    fields_res = client.get("/career-fields", headers=headers)
    assert fields_res.status_code == 200
    fields = fields_res.json()
    assert len(fields) == 1
    backend_field = fields[0]
    assert backend_field["slug"] == "backend-engineering"

    paths_res = client.get(
        f"/career-fields/{backend_field['id']}/technology-paths",
        headers=headers,
    )
    assert paths_res.status_code == 200
    paths = paths_res.json()
    slugs = {p["slug"]: p for p in paths}
    assert set(slugs.keys()) == {
        "python-fastapi",
        "python-django",
        "nodejs-express",
        "java-spring-boot",
    }

    fastapi_skills_res = client.get(
        f"/technology-paths/{slugs['python-fastapi']['id']}/skills",
        headers=headers,
    )
    django_skills_res = client.get(
        f"/technology-paths/{slugs['python-django']['id']}/skills",
        headers=headers,
    )
    assert fastapi_skills_res.status_code == 200
    assert django_skills_res.status_code == 200

    fastapi_data = fastapi_skills_res.json()
    django_data = django_skills_res.json()

    # Common skills match across both paths without duplication
    fastapi_common_ids = [s["id"] for s in fastapi_data["common_skills"]]
    django_common_ids = [s["id"] for s in django_data["common_skills"]]
    assert fastapi_common_ids == django_common_ids
    assert len(fastapi_common_ids) == 6

    # Shared `python` skill has the same canonical skill ID in both paths
    fastapi_python = next(
        s for s in fastapi_data["path_specific_skills"] if s["slug"] == "python"
    )
    django_python = next(
        s for s in django_data["path_specific_skills"] if s["slug"] == "python"
    )
    assert fastapi_python["id"] == django_python["id"]
    assert len(fastapi_python["topics"]) >= 1


def test_profile_career_field_and_path_validation(
    client: TestClient,
    db_session: Session,
):
    seed_assessment_catalog(db_session)
    headers = _auth_headers(client, email="profilecheck@example.com")

    field_id = client.get("/career-fields", headers=headers).json()[0]["id"]
    path_id = client.get(
        f"/career-fields/{field_id}/technology-paths",
        headers=headers,
    ).json()[0]["id"]

    # Missing career_field_id when technology_path_id is given -> 422
    bad_create = client.post(
        "/profiles/me",
        headers=headers,
        json={"technology_path_id": path_id},
    )
    assert bad_create.status_code == 422

    # Valid field + path succeeds
    good_create = client.post(
        "/profiles/me",
        headers=headers,
        json={
            "college": "IIT Madras",
            "career_goal": "Backend Engineer",
            "experience_level": "Beginner",
            "career_field_id": field_id,
            "technology_path_id": path_id,
        },
    )
    assert good_create.status_code == 201
    data = good_create.json()
    assert data["career_field_id"] == field_id
    assert data["technology_path_id"] == path_id

    # Nonexistent path -> 422 on update
    bad_update = client.put(
        "/profiles/me",
        headers=headers,
        json={
            "career_field_id": field_id,
            "technology_path_id": 99999,
        },
    )
    assert bad_update.status_code == 422
