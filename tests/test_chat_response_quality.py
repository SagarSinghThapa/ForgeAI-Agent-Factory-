"""Regression tests for Live Bridge Chat response quality, LLM client injection, and latency display."""

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from pathlib import Path

from forge.api.app import app
from forge.api.routes import chat
from forge.core.config import settings
from forge.core.llm.base import (
    BaseLLMClient,
    ProviderHealthReport,
    ProviderStatus,
    ProviderConnectionError,
    ProviderTimeoutError,
    LLMProviderError,
)
from forge.core.llm.factory import get_active_llm_client

client = TestClient(app)


class DummyLLMClient(BaseLLMClient):
    """Mock LLM client that returns clean structured conversational answers."""

    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        return (
            '{\n'
            '  "response": "Full-time employees receive 18 days of paid annual leave per year, accrued on a pro-rata basis.",\n'
            '  "citations": [{"filename": "annual_leave_policy.txt", "chunk_id": "doc_annual_leave_70a934_c0000", "excerpt": "18 days of paid annual leave"}],\n'
            '  "refusal": false\n'
            '}'
        )

    async def check_health(self) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_name="Dummy",
            configured_model="dummy",
            status=ProviderStatus.ONLINE,
        )


class FailingLLMClient(BaseLLMClient):
    """Mock LLM client that raises connection or timeout errors."""

    def __init__(self, exc_to_raise: Exception):
        self.exc_to_raise = exc_to_raise

    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        raise self.exc_to_raise

    async def check_health(self) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_name="Failing",
            configured_model="fail",
            status=ProviderStatus.OFFLINE,
            error_detail=str(self.exc_to_raise),
        )


def test_chat_runner_instantiates_with_llm_client(monkeypatch):
    """Verify that chat endpoint initializes AgentRunner with an available LLM client."""
    chat._runner_cache.clear()

    dummy_client = DummyLLMClient()
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: dummy_client)

    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the annual leave allowance for full-time employees?"},
    )
    assert response.status_code == 200
    data = response.json()

    # Must be concise conversational answer, NOT raw chunk dump starting with "According to annual_leave_policy.txt: # SYNTHETIC DATASET"
    assert "SYNTHETIC DATASET" not in data["response"]
    assert "Full-time employees receive 18 days" in data["response"]
    assert data["refusal"] is False
    assert len(data["citations"]) >= 1
    assert data["citations"][0]["verified"] is True
    assert data["latency_ms"] > 0


def test_chat_runner_fallback_when_no_llm_available(monkeypatch):
    """Verify that if no LLM is available, fallback executes safely without crashing."""
    chat._runner_cache.clear()
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: None)

    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the annual leave allowance for full-time employees?"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["refusal"] is False
    assert len(data["citations"]) >= 1
    # Fallback explicit prefix check
    assert "According to" in data["response"]


def test_chat_refusal_boundaries_still_work_with_llm(monkeypatch):
    """Verify refusal boundaries take precedence before LLM generation."""
    chat._runner_cache.clear()
    dummy_client = DummyLLMClient()
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: dummy_client)

    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the executive bonus formula and compensation bracket?"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["refusal"] is True
    assert "executive compensation" in data["refusal_reason"].lower()


def test_chat_handles_llm_connection_error_gracefully(monkeypatch):
    """Verify that when an LLM raises a connection error, runner falls back safely without HTTP 500."""
    chat._runner_cache.clear()
    failing_client = FailingLLMClient(ProviderConnectionError("Connection refused by daemon"))
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: failing_client)

    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the annual leave allowance for full-time employees?"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["refusal"] is False
    assert len(data["citations"]) >= 1
    assert "According to" in data["response"]


def test_chat_handles_llm_timeout_error_gracefully(monkeypatch):
    """Verify that when an LLM raises a timeout, runner falls back safely without HTTP 500."""
    chat._runner_cache.clear()
    failing_client = FailingLLMClient(ProviderTimeoutError("Inference timed out after 120s"))
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: failing_client)

    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the annual leave allowance for full-time employees?"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["refusal"] is False
    assert len(data["citations"]) >= 1


def test_nvidia_provider_not_attempted_without_api_key(monkeypatch):
    """Verify get_active_llm_client does not return NVIDIA client if NVIDIA_API_KEY is unset."""
    monkeypatch.setattr(settings, "nvidia_api_key", None)
    # Mock httpx in factory to simulate Ollama offline
    with patch("httpx.Client.get", side_effect=Exception("Ollama offline")):
        client_res = get_active_llm_client()
        assert client_res is None
