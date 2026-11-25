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
    client = NVIDIANemotronClient(api_key="nvapi-mock-test-key")

    async def mock_post(*args, **kwargs):
        class MockResponse:
            status_code = 429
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
