import json
from threading import Event
import time

import anyio
import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.core.config import LLMSettings, OllamaSettings
from app.main import app
from app.routers.teaching import get_llm_service
from app.services.llm_provider import (
    LocalConcurrencyLimiter,
    OllamaProvider,
    OpenAICompatibleProvider,
)
from app.services.llm_service import LLMService, strip_markdown_json_fences
from app.services.ollama_client import (
    LLMConcurrencyError,
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    OllamaClient,
)


class SampleSkillSummary(BaseModel):
    topic: str = Field(min_length=2)
    difficulty: str = Field(pattern="^(beginner|intermediate|advanced)$")
    key_points: list[str] = Field(min_length=1)


def _ollama_settings() -> OllamaSettings:
    return OllamaSettings(
        OLLAMA_BASE_URL="http://127.0.0.1:11434",
        OLLAMA_MODEL="qwen2.5:1.5b",
        OLLAMA_TIMEOUT_SECONDS=15.0,
        OLLAMA_MAX_TOKENS=300,
        OLLAMA_TEMPERATURE=0.2,
        OLLAMA_MAX_CONTEXT_MESSAGES=8,
    )


def _llm_settings(**overrides) -> LLMSettings:
    defaults = {
        "LLM_PROVIDER": "ollama",
        "LLM_ALLOW_FALLBACK_TO_OLLAMA": False,
        "LLM_MAX_CONCURRENT_LOCAL_REQUESTS": 1,
        "LLM_CONCURRENCY_TIMEOUT_SECONDS": 1.0,
        "OPENAI_COMPAT_BASE_URL": "https://api.example.com/v1",
        "OPENAI_COMPAT_API_KEY": "test-only-placeholder-key",
        "OPENAI_COMPAT_MODEL": "cloud-mini",
        "OPENAI_COMPAT_TIMEOUT_SECONDS": 10.0,
    }
    defaults.update(overrides)
    return LLMSettings(**defaults)


def _mock_ollama_provider(handler) -> tuple[OllamaProvider, httpx.Client]:
    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
    )
    return OllamaProvider(OllamaClient(settings=_ollama_settings(), http_client=mock_http)), mock_http


def test_provider_dispatch_records_active_provider_and_cloud_fallback_policy():
    # 1. Default local Ollama dispatch
    def ollama_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["stream"] is False
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": "Stateless means no stored session."},
                "done_reason": "stop",
                "eval_count": 9,
            },
        )

    ollama_provider, ollama_http = _mock_ollama_provider(ollama_handler)
    service = LLMService(settings=_llm_settings(), primary_provider=ollama_provider)
    res = service.generate_text(prompt="Explain HTTP statelessness.", task_name="tutor_reply")
    assert res.provider == "ollama"
    assert res.model == "qwen2.5:1.5b"
    assert res.fallback_used is False
    assert "Stateless" in res.content
    ollama_http.close()

    # 2. Cloud provider succeeds without touching fallback
    def cloud_ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-only-placeholder-key"
        return httpx.Response(
            200,
            json={
                "model": "cloud-mini",
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "Cloud response"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"completion_tokens": 5},
            },
        )

    cloud_http = httpx.Client(
        base_url="https://api.example.com/v1",
        transport=httpx.MockTransport(cloud_ok_handler),
    )
    cloud_provider = OpenAICompatibleProvider(
        settings=_llm_settings(LLM_PROVIDER="openai_compatible"),
        http_client=cloud_http,
    )
    cloud_service = LLMService(
        settings=_llm_settings(LLM_PROVIDER="openai_compatible", LLM_ALLOW_FALLBACK_TO_OLLAMA=False),
        primary_provider=cloud_provider,
    )
    cloud_res = cloud_service.generate_text(prompt="Hi", task_name="cloud_test")
    assert cloud_res.provider == "openai_compatible"
    assert cloud_res.model == "cloud-mini"
    assert cloud_res.fallback_used is False
    cloud_http.close()

    # 3. Cloud failure does NOT silently fall back when LLM_ALLOW_FALLBACK_TO_OLLAMA=False
    failing_http = httpx.Client(
        base_url="https://api.example.com/v1",
        transport=httpx.MockTransport(lambda _req: httpx.Response(429, json={"error": "rate limit"})),
    )
    failing_cloud = OpenAICompatibleProvider(
        settings=_llm_settings(LLM_PROVIDER="openai_compatible"),
        http_client=failing_http,
    )
    fb_provider, fb_http = _mock_ollama_provider(ollama_handler)
    no_fb_service = LLMService(
        settings=_llm_settings(LLM_PROVIDER="openai_compatible", LLM_ALLOW_FALLBACK_TO_OLLAMA=False),
        primary_provider=failing_cloud,
        fallback_provider=fb_provider,
    )
    with pytest.raises(LLMUnavailableError):
        no_fb_service.generate_text(prompt="Hi", task_name="no_silent_switch")

    # 4. Explicit fallback enabled switches to Ollama and records fallback_used=True
    with_fb_service = LLMService(
        settings=_llm_settings(LLM_PROVIDER="openai_compatible", LLM_ALLOW_FALLBACK_TO_OLLAMA=True),
        primary_provider=failing_cloud,
        fallback_provider=fb_provider,
    )
    fb_res = with_fb_service.generate_text(prompt="Hi", task_name="explicit_fallback")
    assert fb_res.provider == "ollama"
    assert fb_res.fallback_used is True
    failing_http.close()
    fb_http.close()


def test_structured_generation_valid_json_and_markdown_fence_stripping():
    assert strip_markdown_json_fences("```json\n{\"a\": 1}\n```") == '{"a": 1}'
    assert strip_markdown_json_fences("Sure:\n```\n{\"a\": 2}\n```") == '{"a": 2}'

    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = json.loads(request.content.decode("utf-8"))
        assert body["format"] == SampleSkillSummary.model_json_schema()
        assert "properties" in body["messages"][0]["content"]
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {
                    "role": "assistant",
                    "content": '```json\n{"topic": "Indexing", "difficulty": "beginner", "key_points": ["Faster lookups"]}\n```',
                },
                "done_reason": "stop",
                "eval_count": 25,
            },
        )

    provider, http_client = _mock_ollama_provider(handler)
    service = LLMService(settings=_llm_settings(), primary_provider=provider)
    result = service.generate_structured(
        prompt="Summarize B-tree indexing.",
        response_model=SampleSkillSummary,
        task_name="summarize_topic",
    )

    assert calls == 1
    assert result.retry_count == 0
    assert result.provider == "ollama"
    assert result.data.topic == "Indexing"
    assert result.data.difficulty == "beginner"
    assert result.data.key_points == ["Faster lookups"]
    http_client.close()


def test_structured_generation_single_repair_retry_on_validation_error():
    seen_requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_requests.append(body)
        if len(seen_requests) == 1:
            # Invalid difficulty + empty key_points triggers Pydantic ValidationError
            content = json.dumps(
                {"topic": "ACID", "difficulty": "expert", "key_points": []}
            )
        else:
            content = json.dumps(
                {"topic": "ACID", "difficulty": "intermediate", "key_points": ["Atomicity"]}
            )
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": content},
                "done_reason": "stop",
                "eval_count": 20,
            },
        )

    provider, http_client = _mock_ollama_provider(handler)
    service = LLMService(settings=_llm_settings(), primary_provider=provider)

    result = service.generate_structured(
        prompt="Explain database transactions.",
        response_model=SampleSkillSummary,
        task_name="explain_acid",
    )

    assert len(seen_requests) == 2
    assert "Schema validation error" in seen_requests[1]["messages"][1]["content"]
    assert result.retry_count == 1
    assert result.data.difficulty == "intermediate"
    assert result.data.key_points == ["Atomicity"]
    http_client.close()


def test_structured_generation_exhausts_after_single_retry_without_leaking_prompt():
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": "{invalid-json"},
                "done_reason": "stop",
            },
        )

    provider, http_client = _mock_ollama_provider(handler)
    service = LLMService(settings=_llm_settings(), primary_provider=provider)

    with pytest.raises(LLMResponseError) as exc_info:
        service.generate_structured(
            prompt="SECRET_INTERNAL_PROMPT_TEXT",
            response_model=SampleSkillSummary,
            task_name="jd_extract",
        )

    assert calls == 2  # initial attempt + exactly 1 repair retry
    assert "jd_extract" in str(exc_info.value)
    assert "SECRET_INTERNAL_PROMPT_TEXT" not in str(exc_info.value)
    http_client.close()


def test_structured_generation_detects_truncated_done_reason_length():
    calls = 0

    def handler_recovers(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                200,
                json={
                    "model": "qwen2.5:1.5b",
                    "message": {
                        "role": "assistant",
                        "content": '{"topic": "REST", "difficulty": "beginner", "key_points": ["HTTP"]}',
                    },
                    "done_reason": "length",
                },
            )
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {
                    "role": "assistant",
                    "content": '{"topic": "REST", "difficulty": "beginner", "key_points": ["Stateless"]}',
                },
                "done_reason": "stop",
            },
        )

    provider_ok, http_ok = _mock_ollama_provider(handler_recovers)
    svc_ok = LLMService(settings=_llm_settings(), primary_provider=provider_ok)
    res = svc_ok.generate_structured(
        prompt="Explain REST.",
        response_model=SampleSkillSummary,
        task_name="rest_summary",
    )
    assert calls == 2
    assert res.retry_count == 1
    assert res.done_reason == "stop"
    http_ok.close()

    # Always truncated -> raises clean LLMResponseError after single retry
    provider_trunc, http_trunc = _mock_ollama_provider(
        lambda _req: httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": '{"topic": "REST"'},
                "done_reason": "length",
            },
        )
    )
    svc_trunc = LLMService(settings=_llm_settings(), primary_provider=provider_trunc)
    with pytest.raises(LLMResponseError, match="truncated"):
        svc_trunc.generate_structured(
            prompt="Explain REST.",
            response_model=SampleSkillSummary,
            task_name="rest_truncated",
        )
    http_trunc.close()


def test_local_concurrency_limit_enforces_bound_and_releases_slots():
    entered = Event()
    release = Event()

    def slow_handler(_request: httpx.Request) -> httpx.Response:
        entered.set()
        release.wait(timeout=2.0)
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": "Done."},
                "done_reason": "stop",
            },
        )

    provider, http_client = _mock_ollama_provider(slow_handler)
    limiter = LocalConcurrencyLimiter(max_concurrent=1, timeout_seconds=0.05)
    service = LLMService(
        settings=_llm_settings(LLM_MAX_CONCURRENT_LOCAL_REQUESTS=1, LLM_CONCURRENCY_TIMEOUT_SECONDS=0.05),
        primary_provider=provider,
        local_limiter=limiter,
    )

    results: list[str] = []
    errors: list[Exception] = []

    import threading

    def first_worker():
        try:
            r = service.generate_text(prompt="First", task_name="t1")
            results.append(r.content)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    t1 = threading.Thread(target=first_worker)
    t1.start()
    assert entered.wait(timeout=1.0)

    # Second concurrent local call must fail cleanly rather than queuing forever
    with pytest.raises(LLMConcurrencyError):
        service.generate_text(prompt="Second", task_name="t2")

    release.set()
    t1.join(timeout=2.0)
    assert results == ["Done."]
    assert errors == []

    # Slot was released cleanly; third sequential request succeeds
    time.sleep(0.01)
    third = service.generate_text(prompt="Third", task_name="t3")
    assert third.content == "Done."
    http_client.close()


def test_async_structured_wrapper_and_provider_timeout_mapping():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timeout", request=request)

    provider, http_client = _mock_ollama_provider(timeout_handler)
    service = LLMService(settings=_llm_settings(), primary_provider=provider)

    with pytest.raises(LLMTimeoutError):
        anyio.run(
            lambda: service.agenerate_structured(
                prompt="Test async timeout",
                response_model=SampleSkillSummary,
                task_name="async_test",
            )
        )
    http_client.close()

    # Unconfigured OpenAI-compatible provider fails cleanly with LLMUnavailableError
    unconfigured = OpenAICompatibleProvider(
        settings=_llm_settings(
            LLM_PROVIDER="openai_compatible",
            OPENAI_COMPAT_API_KEY=None,
            OPENAI_COMPAT_BASE_URL=None,
            OPENAI_COMPAT_MODEL=None,
        )
    )
    with pytest.raises(LLMUnavailableError):
        unconfigured.check_health()


def test_teaching_health_maps_concurrency_limit_and_llm_service_override(
    client: TestClient,
):
    reg = client.post(
        "/auth/register",
        json={
            "name": "Health Override",
            "email": "health_override@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = client.post(
        "/auth/login",
        data={
            "username": "health_override@example.com",
            "password": "StrongPassword123!",
        },
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    class BusyService:
        def check_health(self):
            raise LLMConcurrencyError("busy")

    app.dependency_overrides[get_llm_service] = lambda: BusyService()
    try:
        res = client.get("/teaching/health", headers=headers)
        assert res.status_code == 429
        assert "busy" in res.json()["detail"].lower()
    finally:
        app.dependency_overrides.pop(get_llm_service, None)
