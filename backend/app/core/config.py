import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    """Authentication and JWT configuration loaded from environment variables."""

    JWT_SECRET_KEY: str | None = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


auth_settings = AuthSettings()


def get_jwt_secret_key() -> str:
    """Return the configured JWT signing key or fail closed if missing."""
    secret_key = os.getenv("JWT_SECRET_KEY") or auth_settings.JWT_SECRET_KEY
    if not secret_key or not secret_key.strip():
        raise RuntimeError(
            "JWT_SECRET_KEY is not configured. Set it in the environment or .env file."
        )
    return secret_key
