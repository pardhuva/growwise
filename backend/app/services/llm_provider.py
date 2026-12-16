from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from threading import BoundedSemaphore, Lock
from typing import Any, Protocol, runtime_checkable

import httpx

from app.core.config import LLMSettings, llm_settings
from app.services.ollama_client import (
    LLMConcurrencyError,
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    OllamaClient,
    get_ollama_client,
)


@dataclass(frozen=True)
class LLMHealthStatus:
    """Provider-agnostic runtime health summary."""

    provider: str
    available: bool
    model: str
    model_available: bool


@dataclass(frozen=True)
class LLMGenerationResult:
    """Normalized text/JSON generation output across providers."""

    content: str
    provider: str
    model: str
    done_reason: str | None = None
    eval_count: int | None = None
    prompt_tokens: int | None = None
    fallback_used: bool = False


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal protocol implemented by all local and cloud LLM providers."""

    provider_name: str
    is_local: bool

    def check_health(self) -> LLMHealthStatus:
        """Check whether the provider and configured model are reachable."""
        ...

    def chat(
        self,
        *,
        messages: Sequence[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        json_schema: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMGenerationResult:
        """Execute a single non-streaming chat completion request."""
        ...

    def close(self) -> None:
        """Release any pooled network resources held by the provider."""
        ...


class LocalConcurrencyLimiter:
    """Bounded semaphore preventing concurrent local CPU requests from queuing."""

    def __init__(
        self,
        max_concurrent: int = 1,
        timeout_seconds: float = 5.0,
    ) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be at least 1.")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        self.max_concurrent = max_concurrent
        self.timeout_seconds = timeout_seconds
        self._semaphore = BoundedSemaphore(max_concurrent)

    @contextmanager
    def acquire(self) -> Iterator[None]:
        """Acquire a local inference slot within `timeout_seconds` or fail fast."""
        acquired = self._semaphore.acquire(timeout=self.timeout_seconds)
        if not acquired:
            raise LLMConcurrencyError(
                "Local AI service is busy; concurrency limit exceeded."
            )
        try:
            yield
        finally:
            self._semaphore.release()


class OllamaProvider:
    """Local LLM provider backed by the existing reusable `OllamaClient`."""

    provider_name = "ollama"
    is_local = True

    def __init__(self, client: OllamaClient | None = None) -> None:
        self._client = client or get_ollama_client()

    def check_health(self) -> LLMHealthStatus:
        status = self._client.check_health()
        return LLMHealthStatus(
            provider=self.provider_name,
            available=status.available,
            model=status.model,
            model_available=status.model_available,
        )

    def chat(
        self,
        *,
        messages: Sequence[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        json_schema: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMGenerationResult:
        result = self._client.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=json_schema or ("json" if json_mode else None),
            timeout_seconds=timeout_seconds,
        )
        return LLMGenerationResult(
            content=result.content,
            provider=self.provider_name,
            model=result.model,
            done_reason=result.done_reason,
            eval_count=result.eval_count,
            prompt_tokens=result.prompt_tokens,
            fallback_used=False,
        )

    def close(self) -> None:
        self._client.close()


class OpenAICompatibleProvider:
    """Optional external HTTPX provider supporting OpenAI-compatible chat APIs."""

    provider_name = "openai_compatible"
    is_local = False

    def __init__(
        self,
        settings: LLMSettings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or llm_settings
        self._client = http_client
        self._owns_client = http_client is None
        self._lock = Lock()

    def _require_configured(self) -> tuple[str, str, str]:
        base_url = (self.settings.OPENAI_COMPAT_BASE_URL or "").strip()
        api_key = (self.settings.OPENAI_COMPAT_API_KEY or "").strip()
        model = (self.settings.OPENAI_COMPAT_MODEL or "").strip()
        if not base_url or not api_key or not model:
            raise LLMUnavailableError(
                "External AI provider is selected but not configured."
            )
        return base_url.rstrip("/"), api_key, model

    def _get_http_client(self) -> httpx.Client:
        if self._client is not None:
            return self._client
        base_url, _, _ = self._require_configured()
        with self._lock:
            if self._client is None:
                self._client = httpx.Client(
                    base_url=base_url,
                    timeout=httpx.Timeout(self.settings.OPENAI_COMPAT_TIMEOUT_SECONDS),
                )
        return self._client

    def close(self) -> None:
        with self._lock:
            if self._owns_client and self._client is not None:
                self._client.close()
                self._client = None

    def check_health(self) -> LLMHealthStatus:
        _, _, model = self._require_configured()
        return LLMHealthStatus(
            provider=self.provider_name,
            available=True,
            model=model,
            model_available=True,
        )

    def chat(
        self,
        *,
        messages: Sequence[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        json_schema: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMGenerationResult:
        _, api_key, model = self._require_configured()
        client = self._get_http_client()
        payload: dict[str, Any] = {
            "model": model,
            "messages": list(messages),
            "temperature": 0.3 if temperature is None else temperature,
            "max_tokens": 400 if max_tokens is None else max_tokens,
        }
        if json_schema and self.settings.OPENAI_COMPAT_SUPPORTS_JSON_SCHEMA:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": json_schema},
            }
        elif json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            response = client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
                timeout=(
                    httpx.USE_CLIENT_DEFAULT
                    if timeout_seconds is None
                    else timeout_seconds
                ),
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("External AI provider timed out.") from exc
        except httpx.RequestError as exc:
            raise LLMUnavailableError(
                "Unable to reach external AI provider."
            ) from exc

        if response.status_code == 429:
            raise LLMUnavailableError("External AI provider rate limit reached.")
        if response.status_code >= 400:
            raise LLMResponseError(
                f"External AI provider returned HTTP status {response.status_code}."
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMResponseError(
                "External AI provider returned invalid JSON."
            ) from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        if not isinstance(choices, list) or not choices:
            raise LLMResponseError("External AI provider returned no choices.")

        first = choices[0]
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError(
                "External AI provider returned empty message content."
            )

        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        completion_tokens = usage.get("completion_tokens")
        prompt_tokens = usage.get("prompt_tokens")
        return LLMGenerationResult(
            content=content,
            provider=self.provider_name,
            model=str(data.get("model") or model),
            done_reason=(
                str(first["finish_reason"])
                if isinstance(first, dict) and first.get("finish_reason") is not None
                else None
            ),
            eval_count=(
                int(completion_tokens)
                if isinstance(completion_tokens, int)
                else None
            ),
            prompt_tokens=prompt_tokens if isinstance(prompt_tokens, int) else None,
            fallback_used=False,
        )
