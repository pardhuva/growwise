from fastapi.testclient import TestClient


def _register_and_login(
    client: TestClient,
    *,
    name: str,
    email: str,
    password: str = "StrongPassword123!",
) -> tuple[int, dict[str, str]]:
    reg_res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg_res.status_code == 201
    user_id = reg_res.json()["id"]

    login_res = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    return user_id, {"Authorization": f"Bearer {token}"}


def test_create_profile_success(client: TestClient):
    user_id, headers = _register_and_login(
        client,
        name="Asha Kumar",
        email="asha@example.com",
    )

    response = client.post(
        "/profiles/me",
        headers=headers,
        json={
            "college": "NIT Surathkal",
            "degree": "B.Tech",
            "branch": "Computer Science",
            "graduation_year": 2027,
            "career_goal": "Backend Engineer",
            "experience_level": "Beginner",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["user_id"] == user_id
    assert data["college"] == "NIT Surathkal"
    assert data["degree"] == "B.Tech"
    assert data["branch"] == "Computer Science"
    assert data["graduation_year"] == 2027
    assert data["career_goal"] == "Backend Engineer"
    assert data["experience_level"] == "Beginner"
    assert "id" in data


def test_create_profile_ignores_body_user_id_and_uses_authenticated_user(
    client: TestClient,
):
    user_id, headers = _register_and_login(
        client,
        name="Ravi",
        email="ravi@example.com",
    )

    response = client.post(
        "/profiles/me",
        headers=headers,
        json={
            "user_id": 99999,
            "college": "Anna University",
            "career_goal": "Backend Engineer",
        },
    )

    assert response.status_code == 201
    assert response.json()["user_id"] == user_id


def test_get_my_profile_success(client: TestClient):
    user_id, headers = _register_and_login(
        client,
        name="Meera",
        email="meera@example.com",
    )

    client.post(
        "/profiles/me",
        headers=headers,
        json={
            "college": "IIIT Hyderabad",
            "degree": "B.Tech",
            "branch": "CSE",
            "graduation_year": 2026,
            "career_goal": "Backend Engineer",
            "experience_level": "Intermediate",
        },
    )

    response = client.get("/profiles/me", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == user_id
    assert data["college"] == "IIIT Hyderabad"
    assert data["graduation_year"] == 2026


def test_update_my_profile_success(client: TestClient):
    user_id, headers = _register_and_login(
        client,
        name="Kiran",
        email="kiran@example.com",
    )

    create_res = client.post(
        "/profiles/me",
        headers=headers,
        json={
            "college": "RVCE",
            "degree": "B.E.",
            "branch": "ISE",
            "graduation_year": 2026,
            "career_goal": "Backend Engineer",
            "experience_level": "Beginner",
        },
    )
    assert create_res.status_code == 201

    update_res = client.put(
        "/profiles/me",
        headers=headers,
        json={
            "college": "RV College of Engineering",
            "degree": "B.E.",
            "branch": "   ",
            "graduation_year": 2027,
            "career_goal": "Senior Backend Track",
            "experience_level": "Intermediate",
        },
    )

    assert update_res.status_code == 200
    data = update_res.json()
    assert data["user_id"] == user_id
    assert data["college"] == "RV College of Engineering"
    assert data["branch"] is None
    assert data["graduation_year"] == 2027
    assert data["experience_level"] == "Intermediate"


def test_profile_endpoints_reject_unauthenticated_requests(client: TestClient):
    post_res = client.post("/profiles/me", json={"college": "Test"})
    get_res = client.get("/profiles/me")
    put_res = client.put("/profiles/me", json={"college": "Test"})

    assert post_res.status_code == 401
    assert get_res.status_code == 401
    assert put_res.status_code == 401


def test_prevent_duplicate_profile_creation(client: TestClient):
    _, headers = _register_and_login(
        client,
        name="Vikram",
        email="vikram@example.com",
    )

    first = client.post(
        "/profiles/me",
        headers=headers,
        json={"college": "VIT"},
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/profiles/me",
        headers=headers,
        json={"college": "VIT Vellore"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Student profile already exists"


def test_missing_profile_returns_404_on_get_and_put(client: TestClient):
    _, headers = _register_and_login(
        client,
        name="NoProfile",
        email="noprofile@example.com",
    )

    get_res = client.get("/profiles/me", headers=headers)
    put_res = client.put(
        "/profiles/me",
        headers=headers,
        json={"college": "Some College"},
    )

    assert get_res.status_code == 404
    assert get_res.json()["detail"] == "Student profile not found"
    assert put_res.status_code == 404
    assert put_res.json()["detail"] == "Student profile not found"

    optional_get = client.get("/profiles/me?allow_missing=true", headers=headers)
    assert optional_get.status_code == 200
    assert optional_get.json() is None


def test_user_cannot_access_or_modify_another_users_profile(client: TestClient):
    user_a_id, headers_a = _register_and_login(
        client,
        name="User A",
        email="usera@example.com",
    )
    user_b_id, headers_b = _register_and_login(
        client,
        name="User B",
        email="userb@example.com",
    )

    client.post(
        "/profiles/me",
        headers=headers_a,
        json={"college": "User A College", "career_goal": "Backend Engineer"},
    )

    # User B has no profile yet and cannot see User A's profile
    assert client.get("/profiles/me", headers=headers_b).status_code == 404
    assert (
        client.put(
            "/profiles/me",
            headers=headers_b,
            json={"college": "Hacked College"},
        ).status_code
        == 404
    )

    # User B creates their own profile; User A's profile stays isolated
    res_b = client.post(
        "/profiles/me",
        headers=headers_b,
        json={"college": "User B College"},
    )
    assert res_b.status_code == 201
    assert res_b.json()["user_id"] == user_b_id

    res_a = client.get("/profiles/me", headers=headers_a)
    assert res_a.status_code == 200
    assert res_a.json()["user_id"] == user_a_id
    assert res_a.json()["college"] == "User A College"
