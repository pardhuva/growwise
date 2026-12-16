import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import OllamaSettings
from app.main import app
from app.services.ollama_client import (
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    OllamaClient,
    close_ollama_client,
    get_ollama_client,
)


def _test_settings(**overrides) -> OllamaSettings:
    defaults = {
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
        "OLLAMA_MODEL": "qwen2.5:1.5b",
        "OLLAMA_TIMEOUT_SECONDS": 15.0,
        "OLLAMA_MAX_TOKENS": 250,
        "OLLAMA_TEMPERATURE": 0.2,
        "OLLAMA_MAX_CONTEXT_MESSAGES": 8,
    }
    defaults.update(overrides)
    return OllamaSettings(**defaults)


def _register_and_login(client: TestClient, *, email: str) -> dict[str, str]:
    reg = client.post(
        "/auth/register",
        json={"name": "AI Tester", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/auth/login",
        data={"username": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_ollama_chat_success_sends_system_and_user_messages_with_limits():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {"role": "assistant", "content": "HTTP is stateless."},
                "done_reason": "stop",
                "eval_count": 12,
            },
        )

    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
    )
    client = OllamaClient(settings=_test_settings(), http_client=mock_http)

    result = client.chat(
        messages=[
            {"role": "system", "content": "You are a patient backend tutor."},
            {"role": "user", "content": "Explain HTTP statelessness briefly."},
        ]
    )

    assert captured["method"] == "POST"
    assert captured["path"] == "/api/chat"
    assert captured["body"]["model"] == "qwen2.5:1.5b"
    assert captured["body"]["stream"] is False
    assert captured["body"]["options"] == {
        "temperature": 0.2,
        "num_predict": 250,
        "num_ctx": 8192,
    }
    assert captured["body"]["messages"] == [
        {"role": "system", "content": "You are a patient backend tutor."},
        {"role": "user", "content": "Explain HTTP statelessness briefly."},
    ]
    assert result.content == "HTTP is stateless."
    assert result.model == "qwen2.5:1.5b"
    assert result.done_reason == "stop"
    assert result.eval_count == 12
    mock_http.close()


def test_ollama_connection_failure_raises_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
    )
    client = OllamaClient(settings=_test_settings(), http_client=mock_http)

    with pytest.raises(LLMUnavailableError):
        client.chat(messages=[{"role": "user", "content": "Hello"}])
    mock_http.close()


def test_ollama_timeout_raises_llm_timeout_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
    )
    client = OllamaClient(settings=_test_settings(), http_client=mock_http)

    with pytest.raises(LLMTimeoutError):
        client.chat(messages=[{"role": "user", "content": "Hello"}])
    mock_http.close()


def test_ollama_http_error_raises_response_error():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "model crash"})

    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
    )
    client = OllamaClient(settings=_test_settings(), http_client=mock_http)

    with pytest.raises(LLMResponseError):
        client.chat(messages=[{"role": "user", "content": "Hello"}])
    mock_http.close()


@pytest.mark.parametrize(
    "response_factory",
    [
        lambda: httpx.Response(200, content=b"not-valid-json"),
        lambda: httpx.Response(200, json=["unexpected", "list"]),
        lambda: httpx.Response(200, json={"model": "qwen2.5:1.5b"}),
        lambda: httpx.Response(
            200,
            json={"model": "qwen2.5:1.5b", "message": {"role": "assistant", "content": "   "}},
        ),
    ],
)
def test_ollama_malformed_chat_responses_raise_response_error(response_factory):
    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(lambda _req: response_factory()),
    )
    client = OllamaClient(settings=_test_settings(), http_client=mock_http)

    with pytest.raises(LLMResponseError):
        client.chat(messages=[{"role": "user", "content": "Hello"}])
    mock_http.close()


def test_ollama_client_reuses_http_client_lifecycle():
    close_ollama_client()
    try:
        first = get_ollama_client()
        second = get_ollama_client()
        assert first is second

        http_a = first._get_http_client()
        http_b = first._get_http_client()
        assert http_a is http_b

        close_ollama_client()
        third = get_ollama_client()
        assert third is not first
    finally:
        close_ollama_client()


def test_teaching_health_requires_authentication(client: TestClient):
    response = client.get("/teaching/health")
    assert response.status_code == 401


def test_teaching_health_available_and_model_missing_without_leaking_urls(
    client: TestClient,
):
    headers = _register_and_login(client, email="health_ok@example.com")

    def ok_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"models": [{"name": "qwen2.5:1.5b", "model": "qwen2.5:1.5b"}]},
        )

    mock_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(ok_handler),
    )
    ollama = OllamaClient(settings=_test_settings(), http_client=mock_http)
    app.dependency_overrides[get_ollama_client] = lambda: ollama
    try:
        res = client.get("/teaching/health", headers=headers)
        assert res.status_code == 200
        body = res.json()
        assert body == {
            "status": "available",
            "available": True,
            "model": "qwen2.5:1.5b",
            "model_available": True,
        }
        assert "11434" not in res.text
        assert "http://" not in res.text
    finally:
        app.dependency_overrides.pop(get_ollama_client, None)
        mock_http.close()

    # Reachable Ollama without configured model installed
    missing_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"models": [{"name": "other:7b"}]})
        ),
    )
    ollama_missing = OllamaClient(settings=_test_settings(), http_client=missing_http)
    app.dependency_overrides[get_ollama_client] = lambda: ollama_missing
    try:
        res = client.get("/teaching/health", headers=headers)
        assert res.status_code == 200
        assert res.json() == {
            "status": "model_unavailable",
            "available": True,
            "model": "qwen2.5:1.5b",
            "model_available": False,
        }
    finally:
        app.dependency_overrides.pop(get_ollama_client, None)
        missing_http.close()


def test_teaching_health_unavailable_and_timeout_status_codes(client: TestClient):
    headers = _register_and_login(client, email="health_down@example.com")

    # Connection error -> 503 with sanitized message
    down_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(
            lambda req: (_ for _ in ()).throw(
                httpx.ConnectError("http://127.0.0.1:11434 refused", request=req)
            )
        ),
    )
    ollama_down = OllamaClient(settings=_test_settings(), http_client=down_http)
    app.dependency_overrides[get_ollama_client] = lambda: ollama_down
    try:
        res = client.get("/teaching/health", headers=headers)
        assert res.status_code == 503
        assert res.json()["detail"] == "Local AI service is unavailable."
        assert "11434" not in res.text
    finally:
        app.dependency_overrides.pop(get_ollama_client, None)
        down_http.close()

    # Timeout -> 504 with sanitized message
    timeout_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(
            lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("timeout", request=req))
        ),
    )
    ollama_timeout = OllamaClient(settings=_test_settings(), http_client=timeout_http)
    app.dependency_overrides[get_ollama_client] = lambda: ollama_timeout
    try:
        res = client.get("/teaching/health", headers=headers)
        assert res.status_code == 504
        assert res.json()["detail"] == "Local AI service timed out."
    finally:
        app.dependency_overrides.pop(get_ollama_client, None)
        timeout_http.close()

    # Malformed /api/tags -> 502 with sanitized message
    bad_http = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"unexpected": True})
        ),
    )
    ollama_bad = OllamaClient(settings=_test_settings(), http_client=bad_http)
    app.dependency_overrides[get_ollama_client] = lambda: ollama_bad
    try:
        res = client.get("/teaching/health", headers=headers)
        assert res.status_code == 502
        assert res.json()["detail"] == "Local AI service returned an invalid response."
    finally:
        app.dependency_overrides.pop(get_ollama_client, None)
        bad_http.close()
