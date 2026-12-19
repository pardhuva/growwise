"""Login sessions for the web app, kept in a cookie that scripts cannot read.

The cookie holds a signed token with two limits: it ends after a period without
use, and after a fixed time however much it is used. It also names a row in
`login_sessions`. Logging out deletes the row, so a copied cookie stops working.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import app_settings, get_jwt_secret_key
from app.core.security import create_access_token, decode_access_token
from app.models.login_session import LoginSession

COOKIE_NAME = "growwise_session"
KNOWN_CLIENT_COOKIE = "growwise_known_client"
KNOWN_CLIENT_DAYS = 30
# Other sites can make a browser send the cookie, but not this header.
APP_HEADER = "X-Growwise-App"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def start_session(db: Session, response: Response, user_id: int) -> None:
    """Sign the browser in, and forget the student's sessions that have ended."""
    now = datetime.now(timezone.utc)
    db.query(LoginSession).filter(
        LoginSession.user_id == user_id, LoginSession.expires_at <= now
    ).delete()
    session = LoginSession(
        id=secrets.token_hex(16),
        user_id=user_id,
        expires_at=now + timedelta(hours=app_settings.SESSION_MAX_HOURS),
    )
    db.add(session)
    db.commit()
    _set_cookie(response, user_id, session.id, now)


def end_session(db: Session, request: Request, response: Response) -> None:
    """Sign the browser out, for every copy of its cookie."""
    payload = decode_access_token(request.cookies.get(COOKIE_NAME, "")) or {}
    if "session" in payload:
        db.query(LoginSession).filter_by(id=payload["session"]).delete()
        db.commit()
    response.delete_cookie(COOKIE_NAME, path="/", **_cookie_flags())


def read_session(db: Session, request: Request, response: Response) -> str | None:
    """Return the session's user id, extending the session when it is due."""
    payload = decode_access_token(request.cookies.get(COOKIE_NAME, ""))
    if payload is None or "started" not in payload or "session" not in payload:
        return None
    if not db.query(LoginSession.id).filter_by(id=payload["session"]).first():
        return None
    if request.method not in SAFE_METHODS and APP_HEADER not in request.headers:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This request did not come from the Growwise app",
        )

    idle_limit = timedelta(minutes=app_settings.SESSION_IDLE_MINUTES)
    remaining = datetime.fromtimestamp(payload["exp"], timezone.utc) - datetime.now(
        timezone.utc
    )
    if remaining < idle_limit / 2:
        started = datetime.fromtimestamp(payload["started"], timezone.utc)
        _set_cookie(response, payload["sub"], payload["session"], started)
    return payload["sub"]


def _cookie_flags() -> dict:
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": app_settings.is_production,
    }


def _set_cookie(
    response: Response, user_id: int | str, session_id: str, started: datetime
) -> None:
    now = datetime.now(timezone.utc)
    lifetime = min(
        timedelta(minutes=app_settings.SESSION_IDLE_MINUTES),
        started + timedelta(hours=app_settings.SESSION_MAX_HOURS) - now,
    )
    if lifetime <= timedelta(0):
        return
    token = create_access_token(
        user_id,
        lifetime,
        extra_claims={"started": int(started.timestamp()), "session": session_id},
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(lifetime.total_seconds()),
        path="/",
        **_cookie_flags(),
    )


def _email_hmac(normalized_email: str) -> str:
    return hmac.new(
        get_jwt_secret_key().encode("utf-8"),
        normalized_email.strip().lower().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def set_known_client(response: Response, normalized_email: str) -> None:
    """Mark the browser as previously authenticated for this email without granting auth."""
    lifetime = timedelta(days=KNOWN_CLIENT_DAYS)
    token = create_access_token(
        "known_client",
        lifetime,
        extra_claims={
            "purpose": "known_client",
            "email_hmac": _email_hmac(normalized_email),
            "cid": secrets.token_hex(8),
        },
    )
    response.set_cookie(
        KNOWN_CLIENT_COOKIE,
        token,
        max_age=int(lifetime.total_seconds()),
        path="/",
        **_cookie_flags(),
    )


def read_known_client(request: Request, normalized_email: str) -> str | None:
    """Return the signed known-client ID if the cookie matches `normalized_email`."""
    payload = decode_access_token(request.cookies.get(KNOWN_CLIENT_COOKIE, ""))
    if not payload or payload.get("purpose") != "known_client":
        return None
    cid = payload.get("cid")
    expected_hmac = payload.get("email_hmac")
    if not isinstance(cid, str) or not cid or not isinstance(expected_hmac, str):
        return None
    if not hmac.compare_digest(expected_hmac, _email_hmac(normalized_email)):
        return None
    return cid
