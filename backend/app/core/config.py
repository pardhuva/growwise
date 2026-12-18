import ipaddress
import os
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PLACEHOLDER_SECRET = "replace-with-a-strong-random-secret-key"


def parse_trusted_proxies(
    raw: str,
) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Parse trusted proxy IPs or CIDRs; wildcard '*' is explicitly forbidden."""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for item in raw.split(","):
        token = item.strip()
        if not token:
            continue
        if token == "*":
            raise ValueError("TRUSTED_PROXY_IPS must never be '*'.")
        networks.append(ipaddress.ip_network(token, strict=False))
    return tuple(networks)


class AppSettings(BaseSettings):
    """How the application is hosted, loaded from environment variables."""

    APP_ENV: Literal["development", "production"] = "development"
    # A web session ends after this long without use...
    SESSION_IDLE_MINUTES: int = Field(default=480, ge=5)
    # ...and after this long in any case.
    SESSION_MAX_HOURS: int = Field(default=168, ge=1)
    # Folder with the built frontend, used only by `app.server`.
    FRONTEND_DIST: str = "../frontend/dist"
    # Comma-separated reverse-proxy IPs or CIDRs allowed to forward client IPs.
    # Empty trusts no forwarded headers; wildcard "*" is refused.
    TRUSTED_PROXY_IPS: str = ""
    # Optional edge-verified single-IP header (e.g. True-Client-IP on Render).
    # Ignored unless the direct socket peer is inside TRUSTED_PROXY_IPS.
    CLIENT_IP_HEADER: str = ""

    # Suggest requirements from a job description. No approach has reached the
    # quality bar in AI_ARCHITECTURE.md yet, so this must stay off for students.
    REQUIREMENT_SUGGESTIONS: Literal["off", "rules", "rules_and_ai"] = "off"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


class AuthSettings(BaseSettings):
    """Authentication and JWT configuration loaded from environment variables."""

    JWT_SECRET_KEY: str | None = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class OllamaSettings(BaseSettings):
    """Local Ollama LLM runtime configuration loaded from environment variables."""

    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5:1.5b"
    # Finds the tutor's reference notes by meaning. Empty, or not installed: they are
    # found by comparing words.
    OLLAMA_EMBEDDING_MODEL: str = "all-minilm"
    OLLAMA_TIMEOUT_SECONDS: float = Field(default=60.0, gt=0)
    OLLAMA_MAX_TOKENS: int = Field(default=400, ge=1, le=4096)
    OLLAMA_TEMPERATURE: float = Field(default=0.3, ge=0.0, le=2.0)
    # Prompt and answer together. Ollama silently drops whatever does not fit, so
    # requests that could reach this size are refused instead.
    OLLAMA_CONTEXT_TOKENS: int = Field(default=8192, ge=1024)
    OLLAMA_MAX_CONTEXT_MESSAGES: int = Field(default=8, ge=1, le=50)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class LLMSettings(BaseSettings):
    """Provider-agnostic LLM routing, fallback, and concurrency settings."""

    LLM_PROVIDER: Literal["ollama", "openai_compatible"] = "ollama"
    LLM_ALLOW_FALLBACK_TO_OLLAMA: bool = False
    LLM_MAX_CONCURRENT_LOCAL_REQUESTS: int = Field(default=1, ge=1, le=8)
    LLM_CONCURRENCY_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0)

    OPENAI_COMPAT_BASE_URL: str | None = None
    OPENAI_COMPAT_API_KEY: str | None = None
    OPENAI_COMPAT_MODEL: str | None = None
    # Some services accept a JSON Schema, others only "answer in JSON".
    OPENAI_COMPAT_SUPPORTS_JSON_SCHEMA: bool = False
    OPENAI_COMPAT_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


app_settings = AppSettings()
auth_settings = AuthSettings()
ollama_settings = OllamaSettings()
llm_settings = LLMSettings()


def get_jwt_secret_key() -> str:
    """Return the configured JWT signing key or fail closed if missing."""
    secret_key = os.getenv("JWT_SECRET_KEY") or auth_settings.JWT_SECRET_KEY
    if not secret_key or not secret_key.strip():
        raise RuntimeError(
            "JWT_SECRET_KEY is not configured. Set it in the environment or .env file."
        )
    return secret_key


def check_production_settings() -> None:
    """Refuse to start in production with settings that are unsafe for students."""
    secret_key = get_jwt_secret_key()
    if app_settings.is_production and (
        secret_key == PLACEHOLDER_SECRET or len(secret_key) < 32
    ):
        raise RuntimeError(
            "JWT_SECRET_KEY must be a random value of at least 32 characters in "
            "production."
        )
    if app_settings.is_production and app_settings.REQUIREMENT_SUGGESTIONS != "off":
        raise RuntimeError(
            "REQUIREMENT_SUGGESTIONS must be off in production until an approach "
            "passes the quality bar in AI_ARCHITECTURE.md."
        )
    if app_settings.is_production and app_settings.TRUSTED_PROXY_IPS.strip():
        try:
            parse_trusted_proxies(app_settings.TRUSTED_PROXY_IPS)
        except ValueError as exc:
            raise RuntimeError(f"Invalid TRUSTED_PROXY_IPS: {exc}") from exc
