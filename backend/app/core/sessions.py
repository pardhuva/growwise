"""Login sessions for the web app, kept in a cookie that scripts cannot read.

The cookie holds a signed token with two limits: it ends after a period without
use, and after a fixed time however much it is used.
"""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, Response, status

from app.core.config import app_settings
from app.core.security import create_access_token, decode_access_token

COOKIE_NAME = "growwise_session"
# Other sites can make a browser send the cookie, but not this header.
APP_HEADER = "X-Growwise-App"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def start_session(response: Response, user_id: int) -> None:
    """Sign the browser in."""
    _set_cookie(response, user_id, datetime.now(timezone.utc))


def end_session(response: Response) -> None:
    """Sign the browser out."""
    response.delete_cookie(COOKIE_NAME, path="/", **_cookie_flags())


def read_session(request: Request, response: Response) -> str | None:
    """Return the session's user id, extending the session when it is due."""
    payload = decode_access_token(request.cookies.get(COOKIE_NAME, ""))
    if payload is None or "started" not in payload:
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
        _set_cookie(response, payload["sub"], started)
    return payload["sub"]


def _cookie_flags() -> dict:
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": app_settings.is_production,
    }


def _set_cookie(response: Response, user_id: int | str, started: datetime) -> None:
    now = datetime.now(timezone.utc)
    lifetime = min(
        timedelta(minutes=app_settings.SESSION_IDLE_MINUTES),
        started + timedelta(hours=app_settings.SESSION_MAX_HOURS) - now,
    )
    if lifetime <= timedelta(0):
        return
    token = create_access_token(
        user_id, lifetime, extra_claims={"started": int(started.timestamp())}
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(lifetime.total_seconds()),
        path="/",
        **_cookie_flags(),
    )
