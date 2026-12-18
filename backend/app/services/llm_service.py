from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
import json
import re
from threading import Lock
from time import perf_counter
from typing import Generic, TypeVar

import anyio
from pydantic import BaseModel, ValidationError

from app.core.config import LLMSettings, llm_settings
from app.models.llm_call import LLMCall
from app.services.llm_call_log import save_llm_call
from app.services.llm_provider import (
    LLMGenerationResult,
    LLMHealthStatus,
    LLMProvider,
    LocalConcurrencyLimiter,
    OllamaProvider,
    OpenAICompatibleProvider,
)
from app.services.ollama_client import (
    LLMConcurrencyError,
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    OllamaClient,
    close_ollama_client,
    get_ollama_client,
)

T = TypeVar("T", bound=BaseModel)

_FENCE_RE = re.compile(
    r"```(?:json)?\s*\n?(.*?)\n?```",
    flags=re.IGNORECASE | re.DOTALL,
)


_OUTCOMES: dict[type[Exception], str] = {
    LLMTimeoutError: "timeout",
    LLMUnavailableError: "unavailable",
    LLMConcurrencyError: "busy",
}


@dataclass(frozen=True)
class _CallContext:
    """What the log needs to know about a call besides its result."""

    task: str
    prompt_version: str | None = None
    is_repair: bool = False
    is_valid: Callable[[LLMGenerationResult], bool] = lambda _result: True


class LLMInvalidOutputError(LLMResponseError):
    """The output did not pass the checks. Says why, so the caller can try again."""

    def __init__(self, reason: str) -> None:
        super().__init__("Structured output validation failed.")
        self.reason = reason


@dataclass(frozen=True)
class StructuredGenerationResult(Generic[T]):
    """Validated Pydantic model output along with provider execution metadata."""

    data: T
    provider: str
    model: str
    task_name: str
    retry_count: int = 0
    fallback_used: bool = False
    done_reason: str | None = None
    eval_count: int | None = None


def strip_markdown_json_fences(raw_text: str) -> str:
    """Remove surrounding or embedded Markdown JSON code fences cleanly."""
    cleaned = raw_text.strip()
    if cleaned.startswith(("{", "[")):
        # Already JSON. A fence inside it belongs to a value, such as a code example.
        return cleaned
    if cleaned.startswith("```"):
        match = _FENCE_RE.search(cleaned)
        if match:
            return match.group(1).strip()
    elif "```" in cleaned:
        match = _FENCE_RE.search(cleaned)
        if match:
            return match.group(1).strip()
    return cleaned


def _format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors()[:5]:
        loc = ".".join(str(item) for item in err.get("loc", ())) or "root"
        msg = str(err.get("msg", "invalid value"))
        parts.append(f"{loc}: {msg}")
    return "; ".join(parts) or "Schema validation failed."


class LLMService:
    """Provider-independent LLM service with structured output validation & limits."""

    def __init__(
        self,
        *,
        settings: LLMSettings | None = None,
        primary_provider: LLMProvider | None = None,
        fallback_provider: LLMProvider | None = None,
        local_limiter: LocalConcurrencyLimiter | None = None,
        on_call: Callable[[LLMCall], None] | None = None,
    ) -> None:
        self._on_call = on_call
        self.settings = settings or llm_settings
        self._local_limiter = local_limiter or LocalConcurrencyLimiter(
            max_concurrent=self.settings.LLM_MAX_CONCURRENT_LOCAL_REQUESTS,
            timeout_seconds=self.settings.LLM_CONCURRENCY_TIMEOUT_SECONDS,
        )

        if primary_provider is not None:
            self.primary_provider = primary_provider
            self.fallback_provider = fallback_provider
        elif self.settings.LLM_PROVIDER == "openai_compatible":
            self.primary_provider = OpenAICompatibleProvider(settings=self.settings)
            self.fallback_provider = (
                fallback_provider or OllamaProvider()
                if self.settings.LLM_ALLOW_FALLBACK_TO_OLLAMA
                else None
            )
        else:
            self.primary_provider = OllamaProvider()
            self.fallback_provider = None

    def check_health(self) -> LLMHealthStatus:
        """Check availability of the configured primary LLM provider."""
        return self.primary_provider.check_health()

    def close(self) -> None:
        """Close owned provider connections."""
        self.primary_provider.close()
        if self.fallback_provider is not None:
            self.fallback_provider.close()

    def _invoke_provider(
        self,
        provider: LLMProvider,
        *,
        messages: Sequence[dict[str, str]],
        temperature: float | None,
        max_tokens: int | None,
        json_mode: bool,
        json_schema: dict | None,
        timeout_seconds: float | None,
    ) -> LLMGenerationResult:
        if provider.is_local:
            with self._local_limiter.acquire():
                return provider.chat(
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    json_schema=json_schema,
                    timeout_seconds=timeout_seconds,
                )
        return provider.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
            json_schema=json_schema,
            timeout_seconds=timeout_seconds,
        )

    def _logged_invoke(
        self, provider: LLMProvider, context: _CallContext, **request
    ) -> LLMGenerationResult:
        """Call a provider and report how it went, whether or not it worked."""
        started = perf_counter()
        result = None
        outcome = "error"
        try:
            result = self._invoke_provider(provider, **request)
            outcome = "ok" if context.is_valid(result) else "invalid_output"
            return result
        except Exception as exc:
            outcome = _OUTCOMES.get(type(exc), "error")
            raise
        finally:
            if self._on_call is not None:
                self._on_call(
                    LLMCall(
                        task=context.task,
                        prompt_version=context.prompt_version,
                        provider=provider.provider_name,
                        model=result.model if result else None,
                        outcome=outcome,
                        is_repair=context.is_repair,
                        is_fallback=provider is self.fallback_provider,
                        duration_ms=round((perf_counter() - started) * 1000),
                        prompt_tokens=result.prompt_tokens if result else None,
                        output_tokens=result.eval_count if result else None,
                    )
                )

    def _chat_with_routing(
        self,
        context: _CallContext,
        *,
        messages: Sequence[dict[str, str]],
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        json_schema: dict | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMGenerationResult:
        try:
            return self._logged_invoke(
                self.primary_provider,
                context,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=json_mode,
                json_schema=json_schema,
                timeout_seconds=timeout_seconds,
            )
        except (LLMUnavailableError, LLMTimeoutError):
            if (
                self.fallback_provider is not None
                and self.settings.LLM_ALLOW_FALLBACK_TO_OLLAMA
            ):
                fallback_result = self._logged_invoke(
                    self.fallback_provider,
                    context,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    json_schema=json_schema,
                    timeout_seconds=timeout_seconds,
                )
                return LLMGenerationResult(
                    content=fallback_result.content,
                    provider=fallback_result.provider,
                    model=fallback_result.model,
                    done_reason=fallback_result.done_reason,
                    eval_count=fallback_result.eval_count,
                    prompt_tokens=fallback_result.prompt_tokens,
                    fallback_used=True,
                )
            raise

    def generate_text(
        self,
        *,
        prompt: str,
        task_name: str,
        prompt_version: str | None = None,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMGenerationResult:
        """Generate a plain-text completion through the configured provider."""
        if not task_name or not task_name.strip():
            raise ValueError("task_name must be a non-empty string.")
        if not prompt or not prompt.strip():
            raise ValueError("prompt must be a non-empty string.")

        messages: list[dict[str, str]] = []
        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt.strip()})
        messages.append({"role": "user", "content": prompt.strip()})

        return self._chat_with_routing(
            _CallContext(task_name, prompt_version),
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
        )

    def _parse_and_validate(
        self,
        result: LLMGenerationResult,
        response_model: type[T],
        task_name: str,
    ) -> tuple[T | None, str | None]:
        if result.done_reason == "length":
            return (
                None,
                f"Output truncated before completion (done_reason='length') for task '{task_name}'.",
            )

        cleaned = strip_markdown_json_fences(result.content)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            return None, f"Invalid JSON syntax: {exc.msg} (line {exc.lineno})."

        try:
            validated = response_model.model_validate(parsed)
        except ValidationError as exc:
            return None, f"Schema validation error: {_format_validation_error(exc)}"

        return validated, None

    def generate_structured(
        self,
        *,
        prompt: str,
        response_model: type[T],
        task_name: str,
        prompt_version: str | None = None,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout_seconds: float | None = None,
        repair: bool = True,
        is_repair: bool = False,
    ) -> StructuredGenerationResult[T]:
        """Generate and Pydantic-validate JSON output with at most one repair retry.

        The repair sees only the output and the schema, so it can fix broken JSON but
        not poor content. With `repair=False`, invalid output raises
        `LLMInvalidOutputError` instead, and the caller repeats its whole task.
        `is_repair` then marks that second try in the call log.
        """
        if not isinstance(response_model, type) or not issubclass(
            response_model, BaseModel
        ):
            raise TypeError("response_model must be a Pydantic BaseModel subclass.")
        if not task_name or not task_name.strip():
            raise ValueError("task_name must be a non-empty string.")
        if not prompt or not prompt.strip():
            raise ValueError("prompt must be a non-empty string.")

        schema = response_model.model_json_schema()
        schema_json = json.dumps(schema, ensure_ascii=True)
        base_system = (
            system_prompt.strip()
            if system_prompt and system_prompt.strip()
            else "You are a precise structured JSON generator."
        )
        system_content = (
            f"{base_system}\n\n"
            f"Respond ONLY with a valid JSON object matching this JSON Schema:\n"
            f"{schema_json}"
        )

        initial_messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": prompt.strip()},
        ]
        def is_valid(result: LLMGenerationResult) -> bool:
            return self._parse_and_validate(result, response_model, task_name)[1] is None

        first_result = self._chat_with_routing(
            _CallContext(
                task_name, prompt_version, is_repair=is_repair, is_valid=is_valid
            ),
            messages=initial_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
            json_schema=schema,
            timeout_seconds=timeout_seconds,
        )

        validated, error_summary = self._parse_and_validate(
            first_result, response_model, task_name
        )
        if validated is not None:
            return StructuredGenerationResult(
                data=validated,
                provider=first_result.provider,
                model=first_result.model,
                task_name=task_name,
                retry_count=0,
                fallback_used=first_result.fallback_used,
                done_reason=first_result.done_reason,
                eval_count=first_result.eval_count,
            )

        if not repair:
            raise LLMInvalidOutputError(error_summary or "")

        # Single bounded repair attempt passing validation error + schema back.
        repair_prompt = (
            f"Your previous response for task '{task_name}' was invalid or incomplete.\n"
            f"Error: {error_summary}\n"
            f"Previous output:\n{first_result.content[:2000]}\n\n"
            f"Return ONLY a concise, complete, valid JSON object matching this JSON Schema "
            f"(no markdown fences or commentary):\n{schema_json}"
        )
        repair_temp = 0.0 if temperature is None else min(temperature, 0.1)
        repair_result = self._chat_with_routing(
            _CallContext(task_name, prompt_version, is_repair=True, is_valid=is_valid),
            messages=[
                {
                    "role": "system",
                    "content": "Fix the invalid JSON so it strictly satisfies the JSON Schema.",
                },
                {"role": "user", "content": repair_prompt},
            ],
            temperature=repair_temp,
            max_tokens=max_tokens,
            json_mode=True,
            json_schema=schema,
            timeout_seconds=timeout_seconds,
        )

        repaired_data, repair_error = self._parse_and_validate(
            repair_result, response_model, task_name
        )
        if repaired_data is not None:
            return StructuredGenerationResult(
                data=repaired_data,
                provider=repair_result.provider,
                model=repair_result.model,
                task_name=task_name,
                retry_count=1,
                fallback_used=(
                    first_result.fallback_used or repair_result.fallback_used
                ),
                done_reason=repair_result.done_reason,
                eval_count=repair_result.eval_count,
            )

        if repair_result.done_reason == "length":
            raise LLMResponseError(
                f"Structured output was truncated after retry for task '{task_name}'."
            )
        raise LLMResponseError(
            f"Structured output validation failed after retry for task '{task_name}'."
        )

    async def agenerate_text(
        self,
        *,
        prompt: str,
        task_name: str,
        prompt_version: str | None = None,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMGenerationResult:
        """Async wrapper running text generation in a worker thread to protect the event loop."""
        return await anyio.to_thread.run_sync(
            partial(
                self.generate_text,
                prompt=prompt,
                task_name=task_name,
                prompt_version=prompt_version,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )

    async def agenerate_structured(
        self,
        *,
        prompt: str,
        response_model: type[T],
        task_name: str,
        prompt_version: str | None = None,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout_seconds: float | None = None,
    ) -> StructuredGenerationResult[T]:
        """Async wrapper running structured generation off the asyncio event loop."""
        return await anyio.to_thread.run_sync(
            partial(
                self.generate_structured,
                prompt=prompt,
                response_model=response_model,
                task_name=task_name,
                prompt_version=prompt_version,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout_seconds=timeout_seconds,
            )
        )


_service_lock = Lock()
_shared_local_limiter: LocalConcurrencyLimiter | None = None
_shared_openai_provider: OpenAICompatibleProvider | None = None


def _get_shared_local_limiter() -> LocalConcurrencyLimiter:
    global _shared_local_limiter
    if _shared_local_limiter is None:
        with _service_lock:
            if _shared_local_limiter is None:
                _shared_local_limiter = LocalConcurrencyLimiter(
                    max_concurrent=llm_settings.LLM_MAX_CONCURRENT_LOCAL_REQUESTS,
                    timeout_seconds=llm_settings.LLM_CONCURRENCY_TIMEOUT_SECONDS,
                )
    return _shared_local_limiter


def _get_shared_openai_provider() -> OpenAICompatibleProvider:
    global _shared_openai_provider
    if _shared_openai_provider is None:
        with _service_lock:
            if _shared_openai_provider is None:
                _shared_openai_provider = OpenAICompatibleProvider(settings=llm_settings)
    return _shared_openai_provider


def build_llm_service(ollama_client: OllamaClient | None = None) -> LLMService:
    """Build an `LLMService` sharing the app-wide limiter and pooled HTTP clients."""
    if llm_settings.LLM_PROVIDER == "openai_compatible":
        return LLMService(
            settings=llm_settings,
            primary_provider=_get_shared_openai_provider(),
            fallback_provider=(
                OllamaProvider(client=ollama_client or get_ollama_client())
                if llm_settings.LLM_ALLOW_FALLBACK_TO_OLLAMA
                else None
            ),
            local_limiter=_get_shared_local_limiter(),
            on_call=save_llm_call,
        )
    return _local_llm_service(ollama_client or get_ollama_client())


def build_local_llm_service() -> LLMService:
    """Build a service that uses Ollama only, whatever LLM_PROVIDER says.

    For private text, such as job descriptions, that must not leave this machine.
    """
    return _local_llm_service(get_ollama_client())


def _local_llm_service(ollama_client: OllamaClient) -> LLMService:
    return LLMService(
        settings=llm_settings,
        primary_provider=OllamaProvider(client=ollama_client),
        fallback_provider=None,
        local_limiter=_get_shared_local_limiter(),
        on_call=save_llm_call,
    )


def close_llm_service() -> None:
    """Close shared LLM providers and reset singleton state on app shutdown."""
    global _shared_openai_provider, _shared_local_limiter
    with _service_lock:
        if _shared_openai_provider is not None:
            _shared_openai_provider.close()
            _shared_openai_provider = None
        _shared_local_limiter = None
    close_ollama_client()
