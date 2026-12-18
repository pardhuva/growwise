from collections.abc import Sequence
from dataclasses import dataclass
from threading import Lock
from typing import Any

import httpx

from app.core.config import OllamaSettings, ollama_settings

_VALID_ROLES = {"system", "user", "assistant"}


class LLMUnavailableError(Exception):
    """Raised when the local Ollama service cannot be reached."""


class LLMTimeoutError(Exception):
    """Raised when a local Ollama request exceeds the configured timeout."""


class LLMResponseError(Exception):
    """Raised when Ollama returns an error status or malformed response body."""


class LLMConcurrencyError(Exception):
    """Raised when local LLM concurrency slots are exhausted within timeout."""


@dataclass(frozen=True)
class OllamaHealthStatus:
    """Health summary returned by `OllamaClient.check_health()`."""

    available: bool
    model: str
    model_available: bool


@dataclass(frozen=True)
class OllamaChatResult:
    """Structured result returned by `OllamaClient.chat()`."""

    content: str
    model: str
    done_reason: str | None = None
    eval_count: int | None = None
    prompt_tokens: int | None = None


class OllamaClient:
    """Reusable HTTPX client for non-streaming local Ollama requests."""

    def __init__(
        self,
        settings: OllamaSettings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or ollama_settings
        self._client = http_client
        self._owns_client = http_client is None
        self._lock = Lock()

    def _get_http_client(self) -> httpx.Client:
        if self._client is not None:
            return self._client
        with self._lock:
            if self._client is None:
                self._client = httpx.Client(
                    base_url=self.settings.OLLAMA_BASE_URL.rstrip("/"),
                    timeout=httpx.Timeout(self.settings.OLLAMA_TIMEOUT_SECONDS),
                )
        return self._client

    def close(self) -> None:
        """Close the underlying HTTPX connection pool if owned by this instance."""
        with self._lock:
            if self._owns_client and self._client is not None:
                self._client.close()
                self._client = None

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        client = self._get_http_client()
        try:
            response = client.request(
                method,
                path,
                json=json_body,
                timeout=(
                    httpx.USE_CLIENT_DEFAULT
                    if timeout_seconds is None
                    else timeout_seconds
                ),
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("Local LLM request timed out.") from exc
        except httpx.RequestError as exc:
            raise LLMUnavailableError("Unable to reach local LLM service.") from exc

        if response.status_code >= 400:
            raise LLMResponseError(
                f"Local LLM returned HTTP status {response.status_code}."
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMResponseError("Local LLM returned invalid JSON.") from exc

        if not isinstance(data, dict):
            raise LLMResponseError("Local LLM returned an unexpected JSON payload.")
        return data

    def check_health(self) -> OllamaHealthStatus:
        """Check whether Ollama is reachable and whether the configured model is installed."""
        data = self._request_json("GET", "/api/tags")
        models = data.get("models")
        if not isinstance(models, list):
            raise LLMResponseError("Malformed Ollama /api/tags response.")

        configured_model = self.settings.OLLAMA_MODEL.strip()
        installed_names: set[str] = set()
        for entry in models:
            if isinstance(entry, dict):
                for key in ("name", "model"):
                    val = entry.get(key)
                    if isinstance(val, str) and val.strip():
                        installed_names.add(val.strip())

        model_available = configured_model in installed_names or (
            f"{configured_model}:latest" in installed_names
        )
        return OllamaHealthStatus(
            available=True,
            model=configured_model,
            model_available=model_available,
        )

    def chat(
        self,
        *,
        messages: Sequence[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: str | dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> OllamaChatResult:
        """Send a non-streaming chat request to Ollama's `/api/chat` endpoint.

        `response_format` may be a JSON Schema, which Ollama then enforces while
        it generates.
        """
        if not messages:
            raise ValueError("messages must contain at least one message.")

        normalized_messages: list[dict[str, str]] = []
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content")
            if role not in _VALID_ROLES:
                raise ValueError(f"Unsupported chat message role: {role!r}")
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Chat message content must be a non-empty string.")
            normalized_messages.append({"role": role, "content": content})

        payload: dict[str, Any] = {
            "model": self.settings.OLLAMA_MODEL,
            "messages": normalized_messages,
            "stream": False,
            "options": {
                "num_ctx": self.settings.OLLAMA_CONTEXT_TOKENS,
                "temperature": (
                    self.settings.OLLAMA_TEMPERATURE
                    if temperature is None
                    else temperature
                ),
                "num_predict": (
                    self.settings.OLLAMA_MAX_TOKENS
                    if max_tokens is None
                    else max_tokens
                ),
            },
        }
        if response_format is not None:
            payload["format"] = response_format

        data = self._request_json(
            "POST", "/api/chat", json_body=payload, timeout_seconds=timeout_seconds
        )
        message_obj = data.get("message")
        if not isinstance(message_obj, dict):
            raise LLMResponseError("Ollama response is missing the 'message' object.")

        content = message_obj.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("Ollama response returned empty message content.")

        eval_count = data.get("eval_count")
        prompt_tokens = data.get("prompt_eval_count")
        if isinstance(prompt_tokens, int) and isinstance(eval_count, int):
            if prompt_tokens + eval_count >= self.settings.OLLAMA_CONTEXT_TOKENS:
                raise LLMResponseError("The text is too long for the local model.")
        return OllamaChatResult(
            content=content,
            model=str(data.get("model") or self.settings.OLLAMA_MODEL),
            done_reason=(
                str(data["done_reason"])
                if data.get("done_reason") is not None
                else None
            ),
            eval_count=int(eval_count) if isinstance(eval_count, int) else None,
            prompt_tokens=prompt_tokens if isinstance(prompt_tokens, int) else None,
        )

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector for each text, from the local embedding model."""
        data = self._request_json(
            "POST",
            "/api/embed",
            json_body={
                "model": self.settings.OLLAMA_EMBEDDING_MODEL,
                "input": list(texts),
            },
        )
        vectors = data.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise LLMResponseError("Malformed Ollama /api/embed response.")
        return vectors


_client_lock = Lock()
_shared_ollama_client: OllamaClient | None = None


def get_ollama_client() -> OllamaClient:
    """Return the shared application-scoped `OllamaClient` instance."""
    global _shared_ollama_client
    if _shared_ollama_client is None:
        with _client_lock:
            if _shared_ollama_client is None:
                _shared_ollama_client = OllamaClient()
    return _shared_ollama_client


def close_ollama_client() -> None:
    """Close and clear the shared `OllamaClient` on application shutdown."""
    global _shared_ollama_client
    with _client_lock:
        if _shared_ollama_client is not None:
            _shared_ollama_client.close()
            _shared_ollama_client = None
