from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.core.config import auth_settings, get_jwt_secret_key

# Uses Argon2 with pwdlib's recommended security parameters.
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    """Verify a plaintext password against a stored Argon2 hash.

    Returns False for missing (NULL) or unrecognized hashes instead of raising.
    """
    if not plain_password or not hashed_password:
        return False
    try:
        return password_hash.verify(plain_password, hashed_password)
    except UnknownHashError:
        return False


def create_access_token(
    subject: str | int,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed HS256 JWT access token with `sub`, `iat`, and `exp` claims."""
    if auth_settings.JWT_ALGORITHM != "HS256":
        raise ValueError("Only HS256 JWT signing is supported.")

    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=auth_settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
        **(extra_claims or {}),
    }
    return jwt.encode(payload, get_jwt_secret_key(), algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate an HS256 JWT access token.

    Returns the decoded payload if valid, or None if the token is invalid or expired.
    """
    if not token:
        return None
    try:
        payload = jwt.decode(
            token,
            get_jwt_secret_key(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except InvalidTokenError:
        return None
    return payload
