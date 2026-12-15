from datetime import timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User


def test_register_success(client: TestClient):
    response = client.post(
        "/auth/register",
        json={
            "name": "Asha Kumar",
            "email": "asha@example.com",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Asha Kumar"
    assert data["email"] == "asha@example.com"
    assert data["is_active"] is True
    assert "id" in data
    assert "created_at" in data
    assert "password" not in data
    assert "password_hash" not in data


def test_register_duplicate_email_rejected(client: TestClient):
    payload = {
        "name": "Asha Kumar",
        "email": "asha@example.com",
        "password": "StrongPassword123!",
    }
    first = client.post("/auth/register", json=payload)
    assert first.status_code == 201

    duplicate = client.post(
        "/auth/register",
        json={
            "name": "Another Asha",
            "email": "ASHA@example.com",
            "password": "DifferentPassword123!",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Email already registered"


def test_password_stored_as_argon2_hash(client: TestClient, db_session: Session):
    plain_password = "StrongPassword123!"
    response = client.post(
        "/auth/register",
        json={
            "name": "Ravi",
            "email": "ravi@example.com",
            "password": plain_password,
        },
    )
    assert response.status_code == 201

    user = db_session.query(User).filter(User.email == "ravi@example.com").first()
    assert user is not None
    assert user.password_hash is not None
    assert user.password_hash != plain_password
    assert user.password_hash.startswith("$argon2")
    assert verify_password(plain_password, user.password_hash) is True


def test_login_success(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "name": "Meera",
            "email": "meera@example.com",
            "password": "StrongPassword123!",
        },
    )

    response = client.post(
        "/auth/login",
        data={"username": "meera@example.com", "password": "StrongPassword123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0


def test_login_incorrect_password_and_unknown_email(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "name": "Meera",
            "email": "meera@example.com",
            "password": "StrongPassword123!",
        },
    )

    bad_pw = client.post(
        "/auth/login",
        data={"username": "meera@example.com", "password": "WrongPassword123!"},
    )
    unknown_email = client.post(
        "/auth/login",
        data={"username": "nobody@example.com", "password": "StrongPassword123!"},
    )

    assert bad_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert bad_pw.json()["detail"] == unknown_email.json()["detail"]
    assert bad_pw.json()["detail"] == "Invalid email or password"


def test_auth_me_with_valid_token(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "name": "Kiran",
            "email": "kiran@example.com",
            "password": "StrongPassword123!",
        },
    )
    login_res = client.post(
        "/auth/login",
        data={"username": "kiran@example.com", "password": "StrongPassword123!"},
    )
    token = login_res.json()["access_token"]

    me_res = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    data = me_res.json()
    assert data["email"] == "kiran@example.com"
    assert data["name"] == "Kiran"
    assert data["is_active"] is True
    assert "password_hash" not in data


def test_auth_me_missing_token_rejected(client: TestClient):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_auth_me_invalid_token_rejected(client: TestClient):
    malformed = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert malformed.status_code == 401

    wrong_sig = jwt.encode(
        {"sub": "1", "exp": 9999999999},
        "completely-wrong-secret-key-at-least-32-bytes",
        algorithm="HS256",
    )
    bad_sig_res = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {wrong_sig}"},
    )
    assert bad_sig_res.status_code == 401

    nonexistent_user_token = create_access_token(subject=99999)
    nonexistent_res = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {nonexistent_user_token}"},
    )
    assert nonexistent_res.status_code == 401


def test_auth_me_expired_token_rejected(client: TestClient):
    reg_res = client.post(
        "/auth/register",
        json={
            "name": "Vikram",
            "email": "vikram@example.com",
            "password": "StrongPassword123!",
        },
    )
    user_id = reg_res.json()["id"]

    expired_token = create_access_token(
        subject=user_id,
        expires_delta=timedelta(seconds=-10),
    )
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_inactive_user_rejected_on_login_and_me(
    client: TestClient,
    db_session: Session,
):
    inactive_user = User(
        name="Inactive Student",
        email="inactive@example.com",
        password_hash=hash_password("StrongPassword123!"),
        is_active=False,
    )
    db_session.add(inactive_user)
    db_session.commit()
    db_session.refresh(inactive_user)

    login_res = client.post(
        "/auth/login",
        data={
            "username": "inactive@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert login_res.status_code == 403

    token = create_access_token(subject=inactive_user.id)
    me_res = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 403


def test_legacy_user_with_null_password_hash_cannot_login(
    client: TestClient,
    db_session: Session,
):
    legacy_user = User(
        name="Legacy User",
        email="legacy@example.com",
        password_hash=None,
        is_active=True,
    )
    db_session.add(legacy_user)
    db_session.commit()

    for candidate in ("anything", "password123", "null"):
        response = client.post(
            "/auth/login",
            data={"username": "legacy@example.com", "password": candidate},
        )
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"

    assert verify_password("", None) is False
    assert verify_password("anything", None) is False
