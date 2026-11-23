import pytest
from pydantic import BaseModel, Field
import httpx

from forge.core.llm.base import (
    extract_json_payload,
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
