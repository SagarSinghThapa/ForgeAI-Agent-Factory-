import pytest
from pydantic import BaseModel, Field
import httpx

from forge.core.llm.base import (
    extract_json_payload,
    LLMProviderError,
    ProviderSchemaError,
    ProviderConnectionError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderStatus,
)
from forge.core.llm.nemotron import NVIDIANemotronClient
from forge.core.llm.ollama import OllamaClient


class SampleSchema(BaseModel):
    name: str = Field(..., description="Agent name")
    score: int = Field(..., description="Quality score")
    active: bool = Field(default=True)


def test_extract_json_markdown_fences():
    text = """Here is your output:
```json
{
  "name": "HR Assistant",
  "score": 95,
  "active": true
}
```
Hope this helps!"""
    payload = extract_json_payload(text)
    assert payload["name"] == "HR Assistant"
    assert payload["score"] == 95
    assert payload["active"] is True


def test_extract_json_bare_object():
    text = '{"name": "Procurement Agent", "score": 88, "active": false}'
    payload = extract_json_payload(text)
    assert payload["name"] == "Procurement Agent"
    assert payload["score"] == 88


def test_extract_json_with_preamble_and_epilogue():
    text = 'Result: {"name": "Embedded", "score": 100} - end of response.'
    payload = extract_json_payload(text)
    assert payload["name"] == "Embedded"
    assert payload["score"] == 100


def test_extract_json_invalid_raises():
    with pytest.raises(ProviderSchemaError):
        extract_json_payload("No json here at all.")

    with pytest.raises(ProviderSchemaError):
        extract_json_payload("")


@pytest.mark.asyncio
async def test_nemotron_missing_key_raises():
    client = NVIDIANemotronClient(api_key="")
    with pytest.raises(ProviderConnectionError, match="NVIDIA_API_KEY is not configured"):
        await client.complete("Hello")


@pytest.mark.asyncio
async def test_nemotron_mock_completion(monkeypatch):
    client = NVIDIANemotronClient(api_key="nvapi-mock-test-key")

    async def mock_post(*args, **kwargs):
        class MockResponse:
            status_code = 200
            def json(self):
                return {
                    "choices": [
                        {"message": {"content": "```json\n{\"name\": \"MockAgent\", \"score\": 90, \"active\": true}\n```"}}
                    ]
                }
        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    result = await client.complete("Generate agent")
    assert "MockAgent" in result

    structured = await client.complete_structured("Generate agent", SampleSchema)
    assert structured.name == "MockAgent"
    assert structured.score == 90


@pytest.mark.asyncio
async def test_nemotron_rate_limit_error(monkeypatch):
    client = NVIDIANemotronClient(api_key="nvapi-mock-test-key", retry_base_delay=0.0)

    async def mock_post(*args, **kwargs):
        class MockResponse:
            status_code = 429
            headers = {}
            text = "Too many requests"
        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with pytest.raises(ProviderRateLimitError):
        await client.complete("Test")


@pytest.mark.asyncio
async def test_ollama_offline_health_report(monkeypatch):
    client = OllamaClient(base_url="http://127.0.0.1:11434/v1")

    async def mock_get(*args, **kwargs):
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    report = await client.check_health()
    assert report.status == ProviderStatus.OFFLINE
    assert report.error_detail is not None


@pytest.mark.asyncio
async def test_nemotron_structured_disables_thinking_and_enforces_floor(monkeypatch):
    client = NVIDIANemotronClient(api_key="nvapi-mock-test-key", reasoning_min_tokens=2048)
    captured_payloads = []

    async def mock_post(self_client, url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)

        class MockResponse:
            status_code = 200
            text = ""

            def json(self):
                return {
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"content": '{"name": "StructuredAgent", "score": 97, "active": true}'},
                        }
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    # 1. General complete() enforces reasoning_min_tokens floor
    await client.complete("Explain policy", max_tokens=256)
    assert captured_payloads[0]["max_tokens"] == 2048
    assert "chat_template_kwargs" not in captured_payloads[0]

    # 2. Structured call disables thinking cleanly
    structured = await client.complete_structured("Return JSON", SampleSchema)
    assert structured.name == "StructuredAgent"
    assert structured.score == 97
    assert captured_payloads[1]["chat_template_kwargs"] == {"enable_thinking": False}


@pytest.mark.asyncio
async def test_nemotron_structured_fallback_when_chat_template_unsupported(monkeypatch):
    client = NVIDIANemotronClient(api_key="nvapi-mock-test-key", reasoning_min_tokens=2048)
    captured_payloads = []

    async def mock_post(self_client, url, **kwargs):
        payload = kwargs.get("json", {})
        captured_payloads.append(payload)

        class MockResponse:
            def __init__(self, code, txt, body=None):
                self.status_code = code
                self.text = txt
                self._body = body or {}

            def json(self):
                return self._body

        if "chat_template_kwargs" in payload:
            return MockResponse(400, "Unknown field: chat_template_kwargs")
        return MockResponse(
            200,
            "",
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"name": "FallbackOK", "score": 85}'}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    structured = await client.complete_structured("Return JSON", SampleSchema)
    assert structured.name == "FallbackOK"
    assert len(captured_payloads) == 2
    assert "chat_template_kwargs" not in captured_payloads[1]
    assert captured_payloads[1]["max_tokens"] >= 2048


@pytest.mark.asyncio
async def test_nemotron_rejects_empty_and_truncated_reasoning_responses(monkeypatch):
    client = NVIDIANemotronClient(api_key="nvapi-mock-test-key")

    async def mock_truncated(*args, **kwargs):
        class MockResponse:
            status_code = 200
            text = ""

            def json(self):
                return {
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {"content": "", "reasoning_content": "Thinking step 1..."},
                        }
                    ],
                    "usage": {"completion_tokens_details": {"reasoning_tokens": 256}},
                }

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_truncated)
    with pytest.raises(ProviderSchemaError, match="reasoning-token budget exhaustion"):
        await client.complete("Test")

    async def mock_whitespace(*args, **kwargs):
        class MockResponse:
            status_code = 200
            text = ""

            def json(self):
                return {"choices": [{"finish_reason": "stop", "message": {"content": "   \n  "}}]}

        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_whitespace)
    with pytest.raises(ProviderSchemaError, match="empty or whitespace-only"):
        await client.complete("Test")


@pytest.mark.asyncio
async def test_nemotron_health_catalog_and_secret_scrubbing(monkeypatch):
    models_data = [{"id": f"other/model-{i}"} for i in range(15)] + [
        {"id": "nvidia/nemotron-3.5-lightning-30b-a3b"}
    ]
    client = NVIDIANemotronClient(
        api_key="nvapi-supersecretkey123456",
        model="nvidia/nemotron-3.5-lightning-30b-a3b",
    )

    async def mock_get(*args, **kwargs):
        class MockResp:
            status_code = 200
            text = ""

            def json(self):
                return {"data": models_data}

        return MockResp()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    report = await client.check_health()
    assert report.status == ProviderStatus.ONLINE

    missing_client = NVIDIANemotronClient(
        api_key="nvapi-supersecretkey123456",
        model="nvidia/nonexistent-model",
    )
    report_missing = await missing_client.check_health()
    assert report_missing.status == ProviderStatus.MODEL_NOT_FOUND
    assert "not found" in report_missing.error_detail.lower()

    async def mock_post_err(*args, **kwargs):
        class MockErrResp:
            status_code = 400
            text = "Bad request with Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secret and nvapi-supersecretkey123456"

        return MockErrResp()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post_err)
    with pytest.raises(LLMProviderError) as exc_info:
        await client.complete("Test")
    assert "nvapi-supersecretkey123456" not in str(exc_info.value)
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in str(exc_info.value)


@pytest.mark.asyncio
async def test_nemotron_retries_429_503_timeout_and_honors_retry_after(monkeypatch):
    import asyncio
    from forge.core.llm import nemotron as nemotron_mod

    sleep_delays = []

    async def fake_sleep(seconds):
        sleep_delays.append(seconds)

    monkeypatch.setattr(nemotron_mod.asyncio, "sleep", fake_sleep)

    # 1. 429 with Retry-After=99 capped at max_retry_delay=5.0, then 503, then 200
    calls = {"n": 0}

    async def mock_post_recover(*args, **kwargs):
        calls["n"] += 1

        class MockResp:
            def __init__(self, code, headers=None, text="", body=None):
                self.status_code = code
                self.headers = headers or {}
                self.text = text
                self._body = body or {}

            def json(self):
                return self._body

        if calls["n"] == 1:
            return MockResp(429, headers={"Retry-After": "99"}, text="Rate limited")
        if calls["n"] == 2:
            return MockResp(503, text="Service unavailable")
        return MockResp(
            200,
            body={"choices": [{"finish_reason": "stop", "message": {"content": "Recovered OK"}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post_recover)
    client = NVIDIANemotronClient(
        api_key="nvapi-mock-test-key",
        max_retries=2,
        retry_base_delay=1.0,
        max_retry_delay=5.0,
    )
    out = await client.complete("Ping")
    assert out == "Recovered OK"
    assert calls["n"] == 3
    assert sleep_delays[0] == 5.0
    assert 0.0 < sleep_delays[1] <= 5.0

    # 2. Timeout exhaustion raises ProviderTimeoutError after 3 attempts
    timeout_calls = {"n": 0}

    async def mock_timeout(*args, **kwargs):
        timeout_calls["n"] += 1
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_timeout)
    with pytest.raises(ProviderTimeoutError):
        await client.complete("Timeout test")
    assert timeout_calls["n"] == 3


@pytest.mark.asyncio
async def test_nemotron_fast_fails_without_retry_on_auth_and_client_errors(monkeypatch):
    for status_code, expected_exc in [
        (401, ProviderConnectionError),
        (403, ProviderConnectionError),
        (404, LLMProviderError),
    ]:
        attempts = {"n": 0}

        async def mock_post(*args, **kwargs):
            attempts["n"] += 1

            class MockResp:
                headers = {}
                text = "Fatal client error"

            MockResp.status_code = status_code
            return MockResp()

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
        client = NVIDIANemotronClient(api_key="nvapi-mock-test-key", max_retries=2, retry_base_delay=0.0)
        with pytest.raises(expected_exc):
            await client.complete("Test")
        assert attempts["n"] == 1


def test_strict_provider_resolution_and_precedence(monkeypatch):
    from forge.core.config import ProviderType
    from forge.core.llm import factory as llm_factory

    # 1. Explicit nemotron with missing key fails fast (never falls back to Ollama)
    monkeypatch.setattr(llm_factory.settings, "nvidia_api_key", None)
    with pytest.raises(ProviderConnectionError, match="NVIDIA_API_KEY"):
        llm_factory.resolve_llm_client("nemotron", strict=True)

    # 2. Explicit ollama when unreachable fails fast (never falls back to Nemotron)
    monkeypatch.setattr(llm_factory.settings, "nvidia_api_key", "nvapi-valid-test-key")

    def mock_get_offline(*args, **kwargs):
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx.Client, "get", mock_get_offline)
    with pytest.raises(ProviderConnectionError, match="unreachable"):
        llm_factory.resolve_llm_client("ollama", strict=True)

    # 3. Explicit ollama when online with installed model returns OllamaClient; missing model fails
    def mock_get_online(*args, **kwargs):
        class MockResp:
            status_code = 200

            def raise_for_status(self):
                return None

            def json(self):
                return {"models": [{"name": "llama3.2:3b"}]}

        return MockResp()

    monkeypatch.setattr(httpx.Client, "get", mock_get_online)
    ollama_client = llm_factory.resolve_llm_client("ollama", model_name="llama3.2:3b", strict=True)
    assert isinstance(ollama_client, OllamaClient)
    assert ollama_client.model == "llama3.2:3b"

    with pytest.raises(ProviderConnectionError, match="not installed"):
        llm_factory.resolve_llm_client("ollama", model_name="nonexistent:99b", strict=True)

    # 4. Unknown provider raises ValueError
    with pytest.raises(ValueError, match="Unsupported LLM provider"):
        llm_factory.resolve_llm_client("gemini", strict=True)

    # 5. get_active_llm_client honors settings.llm_provider (nemotron primary even when Ollama is online)
    monkeypatch.setattr(llm_factory.settings, "llm_provider", ProviderType.NEMOTRON)
    active = llm_factory.get_active_llm_client()
    assert isinstance(active, NVIDIANemotronClient)

    monkeypatch.setattr(llm_factory.settings, "llm_provider", ProviderType.OLLAMA)
    active_ollama = llm_factory.get_active_llm_client()
    assert isinstance(active_ollama, OllamaClient)


@pytest.mark.asyncio
async def test_telemetry_aggregation_and_concurrency(monkeypatch):
    import asyncio
    from forge.core.llm import nemotron as nemotron_mod

    async def _noop_sleep(_):
        return None

    monkeypatch.setattr(nemotron_mod.asyncio, "sleep", _noop_sleep)

    call_idx = {"n": 0}

    async def mock_post(*args, **kwargs):
        call_idx["n"] += 1

        class MockResp:
            def __init__(self, code, body=None):
                self.status_code = code
                self.headers = {}
                self.text = ""
                self._body = body or {}

            def json(self):
                return self._body

        if call_idx["n"] == 1:
            return MockResp(503)
        return MockResp(
            200,
            {
                "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}],
                "usage": {
                    "prompt_tokens": 20,
                    "completion_tokens": 12,
                    "completion_tokens_details": {"reasoning_tokens": 5},
                },
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    client = NVIDIANemotronClient(api_key="mock-key", max_retries=2, retry_base_delay=0.0)
    await asyncio.gather(client.complete("A"), client.complete("B"), client.complete("C"))

    snap = client.get_telemetry()
    assert snap.provider == "nemotron"
    assert snap.call_count == 3
    assert snap.retry_count == 1
    assert snap.usage_reported_calls == 3
    assert snap.prompt_tokens == 60
    assert snap.completion_tokens == 36
    assert snap.reasoning_tokens == 15
    assert snap.total_latency_ms >= 0.0
    assert snap.last_latency_ms is not None

    client.reset_telemetry()
    reset_snap = client.get_telemetry()
    assert reset_snap.call_count == 0
    assert reset_snap.prompt_tokens is None


@pytest.mark.asyncio
async def test_telemetry_does_not_fabricate_missing_usage(monkeypatch):
    async def mock_post(*args, **kwargs):
        class MockResp:
            status_code = 200
            headers = {}
            text = ""

            def json(self):
                return {"choices": [{"finish_reason": "stop", "message": {"content": "No usage block"}}]}

        return MockResp()

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    client = NVIDIANemotronClient(api_key="mock-key")
    await client.complete("Test")
    snap = client.get_telemetry()
    assert snap.call_count == 1
    assert snap.usage_reported_calls == 0
    assert snap.prompt_tokens is None
    assert snap.completion_tokens is None
    assert snap.reasoning_tokens is None


@pytest.mark.live_llm
@pytest.mark.asyncio
async def test_live_nvidia_health_and_completion():
    from forge.core.config import settings

    if not settings.nvidia_api_key or not settings.nvidia_api_key.strip():
        pytest.skip("NVIDIA_API_KEY not configured")

    client = NVIDIANemotronClient()
    health = await client.check_health()
    assert health.status == ProviderStatus.ONLINE, f"Health check failed: {health}"

    text = await client.complete("Reply concisely with the word READY.")
    assert len(text.strip()) > 0

    snap = client.get_telemetry()
    assert snap.provider == "nemotron"
    assert snap.model == settings.nvidia_model
    assert snap.call_count == 1
    assert snap.last_latency_ms is not None and snap.last_latency_ms > 0


@pytest.mark.live_llm
@pytest.mark.asyncio
async def test_live_nvidia_structured_json():
    from forge.core.config import settings

    if not settings.nvidia_api_key or not settings.nvidia_api_key.strip():
        pytest.skip("NVIDIA_API_KEY not configured")

    client = NVIDIANemotronClient()
    result = await client.complete_structured(
        prompt="Return a SampleSchema object with name='NemotronOK', score=99, active=true.",
        schema=SampleSchema,
    )
    assert result.name == "NemotronOK"
    assert result.score == 99
    assert result.active is True

    snap = client.get_telemetry()
    assert snap.call_count >= 1
    assert snap.reasoning_tokens in (0, None)
