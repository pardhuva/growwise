"""Sessions, rate limits, error responses, logs and the production server."""

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core import config, observability, sessions
from app.core.rate_limit import AttemptLimiter
from app.core.security import create_access_token
from app.core.sessions import APP_HEADER, COOKIE_NAME
from app.models.login_session import LoginSession
from app.main import app
from app.server import MAX_BODY_BYTES, create_server

PASSWORD = "StrongPassword123!"
EMAIL = "asha@example.com"
FROM_APP = {APP_HEADER: "1"}


def _register(client: TestClient, email: str = EMAIL) -> None:
    body = {"name": "Asha", "email": email, "password": PASSWORD}
    assert client.post("/auth/register", json=body).status_code == 201


def _sign_in(client: TestClient, password: str = PASSWORD, email: str = EMAIL):
    return client.post("/auth/session", data={"username": email, "password": password})


# --- Sessions --------------------------------------------------------------


def test_session_cookie_signs_in_and_out(client: TestClient):
    _register(client)
    assert client.get("/auth/me").status_code == 401

    response = _sign_in(client)
    assert response.status_code == 200
    assert response.json()["email"] == EMAIL
    assert "token" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "secure" not in cookie

    assert client.get("/auth/me").json()["email"] == EMAIL
    assert client.delete("/auth/session").status_code == 204
    assert client.get("/auth/me").status_code == 401
    # Signing out twice is harmless.
    assert client.delete("/auth/session").status_code == 204


def test_logging_out_ends_copied_cookies_but_not_other_browsers(client: TestClient):
    _register(client)
    _sign_in(client)
    copied = {"Cookie": f"{COOKIE_NAME}={client.cookies[COOKIE_NAME]}"}
    client.cookies.clear()
    _sign_in(client)
    other = {"Cookie": f"{COOKIE_NAME}={client.cookies[COOKIE_NAME]}"}
    client.cookies.clear()
    assert client.get("/auth/me", headers=copied).status_code == 200

    assert client.delete("/auth/session", headers=copied).status_code == 204

    assert client.get("/auth/me", headers=copied).status_code == 401
    assert client.get("/auth/me", headers=other).status_code == 200


def test_cookie_token_is_not_accepted_as_a_bearer_token(client: TestClient):
    """It would keep working after logging out."""
    _register(client)
    _sign_in(client)
    bearer = {"Authorization": f"Bearer {client.cookies[COOKIE_NAME]}"}
    client.cookies.clear()
    assert client.get("/auth/me", headers=bearer).status_code == 401


def test_signing_in_removes_the_students_ended_sessions(
    client: TestClient, db_session: Session
):
    _register(client)
    _sign_in(client)
    old = db_session.query(LoginSession).one()
    old_id = old.id
    old.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()

    _sign_in(client)

    assert db_session.query(LoginSession).count() == 1
    assert db_session.query(LoginSession).one().id != old_id


def test_wrong_password_starts_no_session(client: TestClient):
    _register(client)
    response = _sign_in(client, password="wrong-password")
    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_cookie_is_secure_in_production(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    _register(client)
    monkeypatch.setattr(config.app_settings, "APP_ENV", "production")
    assert "secure" in _sign_in(client).headers["set-cookie"].lower()


def test_other_sites_cannot_use_the_cookie_to_change_data(client: TestClient):
    _register(client)
    _sign_in(client)
    body = {"title": "T", "company_name": "C", "job_description": "D"}

    assert client.post("/opportunities", json=body).status_code == 403
    assert client.get("/opportunities").json()["total"] == 0
    assert client.post("/opportunities", json=body, headers=FROM_APP).status_code == 201


def _cookie_token(minutes_left: float, started_hours_ago: float, **extra) -> str:
    started = datetime.now(timezone.utc) - timedelta(hours=started_hours_ago)
    return create_access_token(
        1,
        timedelta(minutes=minutes_left),
        extra_claims={"started": int(started.timestamp()), **extra},
    )


def test_session_is_extended_only_when_due_and_never_past_its_limit(
    client: TestClient,
    db_session: Session,
):
    _register(client)
    _sign_in(client)
    session_id = db_session.query(LoginSession).one().id

    def use(token: str):
        client.cookies.clear()
        return client.get("/auth/me", headers={"Cookie": f"{COOKIE_NAME}={token}"})

    fresh = use(_cookie_token(minutes_left=479, started_hours_ago=0, session=session_id))
    assert fresh.status_code == 200 and "set-cookie" not in fresh.headers

    due = use(_cookie_token(minutes_left=60, started_hours_ago=10, session=session_id))
    assert "max-age=28800" in due.headers["set-cookie"].lower()

    # 167.5 of 168 hours used: half an hour is left, not another eight.
    nearly_over = use(_cookie_token(minutes_left=20, started_hours_ago=167.5, session=session_id))
    age = int(nearly_over.headers["set-cookie"].lower().split("max-age=")[1].split(";")[0])
    assert 1790 <= age <= 1800

    assert use(_cookie_token(minutes_left=-1, started_hours_ago=9, session=session_id)).status_code == 401


def test_cookie_without_a_known_session_is_refused(client: TestClient):
    """Also covers cookies from before sessions were stored."""
    _register(client)
    for extra in ({}, {"session": "unknown"}):
        token = _cookie_token(minutes_left=60, started_hours_ago=1, **extra)
        headers = {"Cookie": f"{COOKIE_NAME}={token}"}
        assert client.get("/auth/me", headers=headers).status_code == 401


def test_bearer_token_is_not_accepted_as_a_session(client: TestClient):
    _register(client)
    cookie = {"Cookie": f"{COOKIE_NAME}={create_access_token(1)}"}
    assert client.get("/auth/me", headers=cookie).status_code == 401


# --- Rate limits -----------------------------------------------------------


def test_limiter_uses_a_sliding_window():
    now = [0.0]
    limiter = AttemptLimiter(limit=2, window_seconds=10, clock=lambda: now[0])
    limiter.hit("a")
    now[0] = 6
    limiter.hit("a")
    limiter.hit("b")
    with pytest.raises(HTTPException) as refused:
        limiter.hit("a")
    assert refused.value.status_code == 429
    assert refused.value.headers == {"Retry-After": "4"}
    now[0] = 10
    limiter.hit("a")
    limiter.reset("a")
    limiter.hit("a")


def test_limiter_forgets_old_keys(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.core.rate_limit.MAX_TRACKED_KEYS", 3)
    now = [0.0]
    limiter = AttemptLimiter(limit=1, window_seconds=10, clock=lambda: now[0])
    for key in "abc":
        limiter.hit(key)
    now[0] = 11
    limiter.hit("d")
    assert set(limiter._attempts) == {"d"}


def test_password_guessing_is_stopped_for_one_account_only(client: TestClient):
    _register(client)
    for _ in range(10):
        assert _sign_in(client, password="wrong-password").status_code == 401
    blocked = _sign_in(client)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    # Both ways of logging in share the limit.
    form = {"username": EMAIL.upper(), "password": PASSWORD}
    assert client.post("/auth/login", data=form).status_code == 429
    assert _sign_in(client, email="other@example.com").status_code == 401


def test_successful_logins_do_not_use_up_attempts(client: TestClient):
    _register(client)
    for _ in range(3):
        for _ in range(5):
            assert _sign_in(client, password="wrong-password").status_code == 401
        assert _sign_in(client).status_code == 200


def test_registration_is_limited(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.routers.auth.registrations._limit", 1)
    _register(client)
    body = {"name": "B", "email": "b@example.com", "password": PASSWORD}
    assert client.post("/auth/register", json=body).status_code == 429


# --- Errors and logs -------------------------------------------------------


def test_validation_errors_do_not_repeat_the_password(client: TestClient):
    body = {"name": "A", "email": "not-an-email", "password": "my-secret-pass"}
    response = client.post("/auth/register", json=body)
    assert response.status_code == 422
    assert "my-secret-pass" not in response.text
    assert response.json()["detail"][0]["loc"] == ["body", "email"]


def test_text_that_cannot_be_encoded_is_a_validation_error(client: TestClient):
    response = client.post(
        "/auth/register",
        content=b'{"name": "\\ud800", "email": "bad", "password": "x"}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_unexpected_errors_are_logged_but_not_shown(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    def fail(*_args, **_kwargs):
        raise RuntimeError("private detail")

    _register(client)
    _sign_in(client)
    monkeypatch.setattr("app.routers.opportunities.list_opportunities_for_user", fail)
    response = client.get("/opportunities?limit=5")

    assert response.status_code == 500
    reference = response.headers["x-request-id"]
    assert reference in response.json()["detail"]
    assert "private detail" not in response.text
    error = next(r for r in caplog.records if r.message == "Unhandled error")
    assert error.fields["request_id"] == reference
    assert "private detail" in caplog.text


def test_request_logs_hold_no_private_values(
    client: TestClient, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.INFO, logger="growwise")
    _register(client)
    _sign_in(client)
    client.get("/opportunities/4242?note=private-query")

    record = caplog.records[-1]
    line = json.loads(observability.JsonFormatter().format(record))
    assert line["route"] == "/opportunities/{opportunity_id}"
    assert (line["method"], line["status"]) == ("GET", 404)
    everything = " ".join(observability.JsonFormatter().format(r) for r in caplog.records)
    for private in (EMAIL, PASSWORD, "4242", "private-query"):
        assert private not in everything


def test_readiness_checks_the_database(client: TestClient):
    assert client.get("/health/ready").json() == {"status": "ready"}


# --- Production server -----------------------------------------------------


@pytest.mark.parametrize("secret", ["short", config.PLACEHOLDER_SECRET])
def test_production_refuses_a_weak_secret(monkeypatch: pytest.MonkeyPatch, secret: str):
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    config.check_production_settings()
    monkeypatch.setattr(config.app_settings, "APP_ENV", "production")
    with pytest.raises(RuntimeError, match="at least 32 characters"):
        config.check_production_settings()


@pytest.fixture()
def site(client: TestClient, tmp_path: Path) -> TestClient:
    """The deployed application, with a tiny stand-in for the built frontend."""
    frontend = tmp_path / "dist"
    (frontend / "assets").mkdir(parents=True)
    (frontend / "index.html").write_text("<title>Growwise</title>")
    (frontend / "favicon.svg").write_text("<svg/>")
    (frontend / "assets" / "app.js").write_text("run()")
    (tmp_path / "secret.txt").write_text("secret")
    return TestClient(create_server(frontend))


def test_server_serves_pages_files_and_the_api(site: TestClient):
    for page in ("/", "/opportunities/5", "/unknown/page"):
        assert "Growwise" in site.get(page).text
    assert site.get("/assets/app.js").text == "run()"
    assert site.get("/favicon.svg").text == "<svg/>"
    assert site.get("/assets/missing.js").status_code == 404
    assert site.get("/api/health").json() == {"status": "healthy"}
    # A wrong API address is an error, never the web page.
    missing = site.get("/api/missing")
    assert missing.status_code == 404
    assert missing.headers["content-type"] == "application/json"


@pytest.mark.parametrize(
    "path", ["/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/..%5csecret.txt"]
)
def test_server_never_serves_files_outside_the_frontend(site: TestClient, path: str):
    assert "secret" not in site.get(path).text


def test_server_protects_every_response(site: TestClient):
    for path in ("/", "/assets/app.js", "/api/health", "/api/missing"):
        headers = site.get(path).headers
        assert "frame-ancestors 'none'" in headers["content-security-policy"]
        assert headers["x-content-type-options"] == "nosniff"
    assert site.get("/api/health").headers["cache-control"] == "no-store"


def test_server_rejects_very_large_requests(site: TestClient):
    response = site.post("/api/auth/register", content=b"x" * (MAX_BODY_BYTES + 1))
    assert response.status_code == 413
    streamed = site.post("/api/auth/register", content=iter([b"x"]))
    assert streamed.status_code == 413


def test_session_works_through_the_server(site: TestClient):
    body = {"name": "Asha", "email": EMAIL, "password": PASSWORD}
    assert site.post("/api/auth/register", json=body).status_code == 201
    form = {"username": EMAIL, "password": PASSWORD}
    assert site.post("/api/auth/session", data=form).status_code == 200
    assert site.get("/api/auth/me").json()["email"] == EMAIL


def test_server_needs_a_built_frontend(tmp_path: Path):
    with pytest.raises(RuntimeError, match="npm run build"):
        create_server(tmp_path)


# --- Trusted proxy & IP rate-limit spoofing defenses ------------------------


def _make_request(
    peer_host: str | None,
    headers: list[tuple[str, str]] | None = None,
):
    from starlette.requests import Request

    raw_headers = [
        (name.lower().encode("latin1"), value.encode("latin1"))
        for name, value in (headers or [])
    ]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/auth/login",
        "headers": raw_headers,
        "client": (peer_host, 12345) if peer_host is not None else None,
    }
    return Request(scope)


def test_client_address_never_trusts_forged_leftmost_or_spoofed_headers(
    monkeypatch: pytest.MonkeyPatch,
):
    from app.core.rate_limit import client_address

    monkeypatch.setattr(
        config.app_settings,
        "TRUSTED_PROXY_IPS",
        "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16",
    )
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "")

    # 1. Forged leftmost X-Forwarded-For: rightmost untrusted IP wins, never leftmost.
    req = _make_request(
        "10.0.1.5",
        [("X-Forwarded-For", "1.1.1.1, 198.51.100.7, 10.0.0.2")],
    )
    assert client_address(req) == "198.51.100.7"

    # 2. Multiple forwarded headers and multiple hops strip only trusted proxies.
    req_multi = _make_request(
        "172.16.4.10",
        [
            ("X-Forwarded-For", "9.9.9.9, 203.0.113.44"),
            ("X-Forwarded-For", "10.1.2.3, 192.168.1.9"),
        ],
    )
    assert client_address(req_multi) == "203.0.113.44"

    # 3. Missing forwarded headers from trusted proxy fall back safely to peer IP.
    assert client_address(_make_request("10.0.1.5")) == "10.0.1.5"
    assert client_address(_make_request(None)) == "unknown"

    # 4. Malformed rightmost IP fails closed to socket peer rather than falling left.
    req_bad = _make_request(
        "10.0.1.5",
        [("X-Forwarded-For", "1.1.1.1, 198.51.100.7, not-an-ip")],
    )
    assert client_address(req_bad) == "10.0.1.5"

    # 5. Direct client bypassing trusted proxy cannot spoof either header.
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "True-Client-IP")
    direct = _make_request(
        "203.0.113.50",
        [
            ("True-Client-IP", "8.8.8.8"),
            ("X-Forwarded-For", "8.8.4.4"),
        ],
    )
    assert client_address(direct) == "203.0.113.50"


def test_client_address_prefers_valid_platform_header_only_from_trusted_proxy(
    monkeypatch: pytest.MonkeyPatch,
):
    from app.core.rate_limit import client_address

    monkeypatch.setattr(config.app_settings, "TRUSTED_PROXY_IPS", "10.0.0.0/8")
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "True-Client-IP")

    # Legitimate Render request: edge sets single True-Client-IP alongside XFF hops.
    legit = _make_request(
        "10.2.3.4",
        [
            ("True-Client-IP", "2001:0db8:0000:0000:0000:0000:0000:0001"),
            ("X-Forwarded-For", "9.9.9.9, 172.68.10.2, 10.2.3.4"),
        ],
    )
    # Canonical IPv6 normalization prevents representation variants bypassing limits.
    assert client_address(legit) == "2001:db8::1"

    # Duplicate or malformed platform header is ignored and falls back safely.
    dup = _make_request(
        "10.2.3.4",
        [
            ("True-Client-IP", "1.1.1.1"),
            ("True-Client-IP", "2.2.2.2"),
            ("X-Forwarded-For", "198.51.100.88, 10.2.3.4"),
        ],
    )
    assert client_address(dup) == "198.51.100.88"

    malformed = _make_request(
        "10.2.3.4",
        [
            ("True-Client-IP", "1.1.1.1, 2.2.2.2"),
            ("X-Forwarded-For", "bad-value"),
        ],
    )
    assert client_address(malformed) == "10.2.3.4"


def test_wildcard_trusted_proxies_refused_in_production_and_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
):
    from app.core.rate_limit import client_address

    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 32)
    monkeypatch.setattr(config.app_settings, "APP_ENV", "production")
    monkeypatch.setattr(config.app_settings, "TRUSTED_PROXY_IPS", "*")
    with pytest.raises(RuntimeError, match="TRUSTED_PROXY_IPS"):
        config.check_production_settings()

    # Even if called directly with "*", forwarded headers are ignored.
    req = _make_request("10.0.1.5", [("X-Forwarded-For", "1.2.3.4")])
    assert client_address(req) == "10.0.1.5"


def _with_peer(target_app, peer_ip: str):
    async def wrapper(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            scope = {**scope, "client": (peer_ip, 12345)}
        await target_app(scope, receive, send)

    return wrapper


def test_spoofed_xff_cannot_bypass_login_or_registration_rate_limits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    _register(client)
    monkeypatch.setattr(
        config.app_settings,
        "TRUSTED_PROXY_IPS",
        "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16",
    )
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "True-Client-IP")
    monkeypatch.setattr("app.routers.auth.login_attempts._limit", 3)
    monkeypatch.setattr("app.routers.auth.registrations._limit", 2)

    proxied = TestClient(_with_peer(app, "10.10.0.5"))

    # Attacker rotates forged leftmost XFF values on every login from the same real IP.
    for attempt in range(3):
        res = proxied.post(
            "/auth/session",
            data={"username": EMAIL, "password": "wrong-password"},
            headers={
                "True-Client-IP": "198.51.100.77",
                "X-Forwarded-For": f"203.0.113.{attempt + 1}, 198.51.100.77, 10.10.0.5",
            },
        )
        assert res.status_code == 401

    blocked_login = proxied.post(
        "/auth/session",
        data={"username": EMAIL, "password": PASSWORD},
        headers={
            "True-Client-IP": "198.51.100.77",
            "X-Forwarded-For": "203.0.113.250, 198.51.100.77, 10.10.0.5",
        },
    )
    assert blocked_login.status_code == 429

    # Another legitimate Render visitor still gets their own bucket.
    other_visitor = proxied.post(
        "/auth/session",
        data={"username": EMAIL, "password": PASSWORD},
        headers={
            "True-Client-IP": "192.0.2.55",
            "X-Forwarded-For": "192.0.2.55, 10.10.0.5",
        },
    )
    assert other_visitor.status_code == 200

    # Rotating forged leftmost XFF without True-Client-IP cannot bypass registration limit.
    for idx in range(2):
        res = proxied.post(
            "/auth/register",
            json={
                "name": f"User {idx}",
                "email": f"u{idx}@example.com",
                "password": PASSWORD,
            },
            headers={"X-Forwarded-For": f"1.2.3.{idx + 1}, 198.51.100.77, 10.10.0.5"},
        )
        assert res.status_code == 201

    blocked_reg = proxied.post(
        "/auth/register",
        json={"name": "User 3", "email": "u3@example.com", "password": PASSWORD},
        headers={"X-Forwarded-For": "8.8.8.8, 198.51.100.77, 10.10.0.5"},
    )
    assert blocked_reg.status_code == 429

    # Direct bypass attempt with spoofed headers hits limit keyed to real socket IP.
    direct_client = TestClient(_with_peer(app, "203.0.113.99"))
    for idx in range(2):
        res = direct_client.post(
            "/auth/register",
            json={
                "name": f"Direct {idx}",
                "email": f"d{idx}@example.com",
                "password": PASSWORD,
            },
            headers={
                "True-Client-IP": f"198.51.100.{idx + 10}",
                "X-Forwarded-For": f"198.51.100.{idx + 20}",
            },
        )
        assert res.status_code == 201
    assert (
        direct_client.post(
            "/auth/register",
            json={"name": "Direct 3", "email": "d3@example.com", "password": PASSWORD},
            headers={
                "True-Client-IP": "198.51.100.99",
                "X-Forwarded-For": "198.51.100.100",
            },
        ).status_code
        == 429
    )


def test_render_failsafe_empty_proxy_settings_use_tcp_peer_and_enforce_limits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.rate_limit import client_address

    _register(client)
    monkeypatch.setattr(config.app_settings, "TRUSTED_PROXY_IPS", "")
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "")
    monkeypatch.setattr("app.routers.auth.login_failures._limit", 3)
    monkeypatch.setattr("app.routers.auth.registrations._limit", 2)

    req = _make_request(
        "10.10.0.5",
        [
            ("X-Forwarded-For", "198.51.100.10, 10.0.0.1"),
            ("True-Client-IP", "198.51.100.20"),
            ("CF-Connecting-IP", "198.51.100.30"),
        ],
    )
    assert client_address(req) == "10.10.0.5"

    render_client = TestClient(_with_peer(app, "10.10.0.5"))

    # Per-account login failure limits enforce despite rotating forged headers.
    for attempt in range(3):
        res = render_client.post(
            "/auth/session",
            data={"username": EMAIL, "password": "wrong-password"},
            headers={
                "X-Forwarded-For": f"203.0.113.{attempt + 1}",
                "True-Client-IP": f"198.51.100.{attempt + 1}",
                "CF-Connecting-IP": f"192.0.2.{attempt + 1}",
            },
        )
        assert res.status_code == 401

    assert (
        render_client.post(
            "/auth/session",
            data={"username": EMAIL, "password": PASSWORD},
            headers={
                "X-Forwarded-For": "203.0.113.250",
                "True-Client-IP": "198.51.100.250",
                "CF-Connecting-IP": "192.0.2.250",
            },
        ).status_code
        == 429
    )

    # Registration limits still enforce against TCP peer regardless of forwarded headers.
    for idx in range(2):
        res = render_client.post(
            "/auth/register",
            json={
                "name": f"Render {idx}",
                "email": f"render{idx}@example.com",
                "password": PASSWORD,
            },
            headers={
                "X-Forwarded-For": f"203.0.113.{idx + 10}",
                "True-Client-IP": f"198.51.100.{idx + 10}",
                "CF-Connecting-IP": f"192.0.2.{idx + 10}",
            },
        )
        assert res.status_code == 201

    assert (
        render_client.post(
            "/auth/register",
            json={
                "name": "Render 3",
                "email": "render3@example.com",
                "password": PASSWORD,
            },
            headers={
                "X-Forwarded-For": "8.8.8.8",
                "True-Client-IP": "8.8.4.4",
                "CF-Connecting-IP": "1.1.1.1",
            },
        ).status_code
        == 429
    )


def test_render_rotating_proxy_peers_cannot_bypass_login_failure_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    _register(client)
    monkeypatch.setattr(config.app_settings, "TRUSTED_PROXY_IPS", "")
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "")

    for attempt in range(10):
        proxy_client = TestClient(_with_peer(app, f"10.20.{attempt // 4}.{attempt % 4 + 1}"))
        res = proxy_client.post(
            "/auth/login",
            data={"username": EMAIL, "password": "wrong-password"},
        )
        assert res.status_code == 401

    eleventh = TestClient(_with_peer(app, "10.20.99.99"))
    assert (
        eleventh.post(
            "/auth/login",
            data={"username": EMAIL, "password": "wrong-password"},
        ).status_code
        == 429
    )
    # Unrelated account still succeeds cleanly.
    assert (
        eleventh.post(
            "/auth/login",
            data={"username": "other@example.com", "password": "wrong-password"},
        ).status_code
        == 401
    )


def test_recognized_student_browser_not_locked_out_by_attacker_flood(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.sessions import KNOWN_CLIENT_COOKIE

    _register(client)
    monkeypatch.setattr(config.app_settings, "TRUSTED_PROXY_IPS", "")
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "")

    # Alice signs in from her real browser and logs out; browser retains known-client cookie.
    alice_browser = TestClient(_with_peer(app, "10.30.0.1"))
    login_res = alice_browser.post(
        "/auth/session",
        data={"username": EMAIL, "password": PASSWORD},
    )
    assert login_res.status_code == 200
    known_cookie = login_res.cookies.get(KNOWN_CLIENT_COOKIE)
    assert known_cookie
    assert alice_browser.delete("/auth/session", headers={"X-Growwise-App": "1"}).status_code == 204

    # Known-client cookie cannot authenticate as Bearer token or session cookie.
    assert (
        alice_browser.get(
            "/auth/me", headers={"Authorization": f"Bearer {known_cookie}"}
        ).status_code
        == 401
    )

    # Attacker floods Alice's email across rotating Render proxy IPs without Alice's cookie.
    for attempt in range(10):
        attacker = TestClient(_with_peer(app, f"10.40.{attempt}.{attempt + 1}"))
        assert (
            attacker.post(
                "/auth/session",
                data={"username": EMAIL, "password": "wrong-password"},
            ).status_code
            == 401
        )
    attacker_blocked = TestClient(_with_peer(app, "10.40.99.99"))
    assert (
        attacker_blocked.post(
            "/auth/session",
            data={"username": EMAIL, "password": PASSWORD},
        ).status_code
        == 429
    )

    # Another user's known-client cookie (Bob) or tampered cookie cannot bypass Alice's
    # active account cap while unrecognized devices are throttled.
    _register(client, email="bob@example.com")
    bob_res = alice_browser.post(
        "/auth/session",
        data={"username": "bob@example.com", "password": PASSWORD},
    )
    assert bob_res.status_code == 200
    bob_cookie = bob_res.cookies.get(KNOWN_CLIENT_COOKIE)
    assert bob_cookie

    bob_attacker = TestClient(_with_peer(app, "10.60.1.1"))
    bob_attacker.cookies.set(KNOWN_CLIENT_COOKIE, bob_cookie)
    assert (
        bob_attacker.post(
            "/auth/session",
            data={"username": EMAIL, "password": PASSWORD},
        ).status_code
        == 429
    )

    tampered = TestClient(_with_peer(app, "10.60.1.2"))
    tampered.cookies.set(KNOWN_CLIENT_COOKIE, f"{known_cookie}tamper")
    assert (
        tampered.post(
            "/auth/session",
            data={"username": EMAIL, "password": PASSWORD},
        ).status_code
        == 429
    )

    # Alice's recognized browser can still sign in cleanly even from a rotated proxy peer IP,
    # and proving the password resets the unrecognized-device throttle.
    alice_rotated = TestClient(_with_peer(app, "10.50.1.7"))
    alice_rotated.cookies.set(KNOWN_CLIENT_COOKIE, known_cookie)
    assert (
        alice_rotated.post(
            "/auth/session",
            data={"username": EMAIL, "password": PASSWORD},
        ).status_code
        == 200
    )

    # Even a stolen known-client cookie is rate-limited to 10 bad attempts for that cookie.
    stolen = TestClient(_with_peer(app, "10.70.1.1"))
    stolen.cookies.set(KNOWN_CLIENT_COOKIE, known_cookie)
    for idx in range(10):
        stolen_rotated = TestClient(_with_peer(app, f"10.70.{idx}.9"))
        stolen_rotated.cookies.set(KNOWN_CLIENT_COOKIE, known_cookie)
        assert (
            stolen_rotated.post(
                "/auth/session",
                data={"username": EMAIL, "password": "wrong-password"},
            ).status_code
            == 401
        )
    stolen_final = TestClient(_with_peer(app, "10.70.99.99"))
    stolen_final.cookies.set(KNOWN_CLIENT_COOKIE, known_cookie)
    assert (
        stolen_final.post(
            "/auth/session",
            data={"username": EMAIL, "password": PASSWORD},
        ).status_code
        == 429
    )


def test_first_time_login_after_registration_and_new_device_behavior(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.sessions import KNOWN_CLIENT_COOKIE

    monkeypatch.setattr(config.app_settings, "TRUSTED_PROXY_IPS", "")
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "")

    # 1. Fresh registration sets known-client recognition so first-time login in that
    # browser stays immune to an attacker flooding the email right after signup.
    student_browser = TestClient(_with_peer(app, "10.80.0.1"))
    reg = student_browser.post(
        "/auth/register",
        json={"name": "First Login", "email": "first@example.com", "password": PASSWORD},
    )
    assert reg.status_code == 201
    assert reg.cookies.get(KNOWN_CLIENT_COOKIE)

    for attempt in range(10):
        attacker = TestClient(_with_peer(app, f"10.81.{attempt}.{attempt + 1}"))
        assert (
            attacker.post(
                "/auth/session",
                data={"username": "first@example.com", "password": "wrong-password"},
            ).status_code
            == 401
        )

    # New unrecognized device is blocked during the active flood (fail-closed: never an oracle).
    unrecognized_new_device = TestClient(_with_peer(app, "10.82.0.5"))
    assert (
        unrecognized_new_device.post(
            "/auth/session",
            data={"username": "first@example.com", "password": PASSWORD},
        ).status_code
        == 429
    )

    # The student's registering browser completes first-time login even via a rotated peer,
    # and proving the password safely clears the unrecognized-device block for their new device.
    student_rotated = TestClient(_with_peer(app, "10.80.9.9"))
    student_rotated.cookies.set(
        KNOWN_CLIENT_COOKIE, reg.cookies.get(KNOWN_CLIENT_COOKIE)
    )
    assert (
        student_rotated.post(
            "/auth/session",
            data={"username": "first@example.com", "password": PASSWORD},
        ).status_code
        == 200
    )
    assert (
        unrecognized_new_device.post(
            "/auth/session",
            data={"username": "first@example.com", "password": PASSWORD},
        ).status_code
        == 200
    )


def test_trusted_proxy_ip_prevents_new_device_lockout_by_external_attacker(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    _register(client, email="trusted@example.com")
    monkeypatch.setattr(
        config.app_settings,
        "TRUSTED_PROXY_IPS",
        "127.0.0.1,::1,10.0.0.0/8",
    )
    monkeypatch.setattr(config.app_settings, "CLIENT_IP_HEADER", "")

    # Attacker from 203.0.113.50 exhausts limit on their own client IP.
    for _ in range(10):
        attacker = TestClient(_with_peer(app, "10.1.0.2"))
        assert (
            attacker.post(
                "/auth/session",
                data={"username": "trusted@example.com", "password": "wrong-password"},
                headers={"X-Forwarded-For": "203.0.113.50, 10.1.0.2"},
            ).status_code
            == 401
        )
    assert (
        TestClient(_with_peer(app, "10.1.0.3"))
        .post(
            "/auth/session",
            data={"username": "trusted@example.com", "password": PASSWORD},
            headers={"X-Forwarded-For": "203.0.113.50, 10.1.0.3"},
        )
        .status_code
        == 429
    )

    # Legitimate new device from a different client IP logs in cleanly with zero cookies.
    new_device = TestClient(_with_peer(app, "10.1.0.4"))
    assert (
        new_device.post(
            "/auth/session",
            data={"username": "trusted@example.com", "password": PASSWORD},
            headers={"X-Forwarded-For": "198.51.100.44, 10.1.0.4"},
        ).status_code
        == 200
    )
