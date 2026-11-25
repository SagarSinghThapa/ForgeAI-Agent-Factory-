"""Automated frontend integration and contract validation tests."""

import json
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient

from forge.api.app import app
from forge.api.routes import chat
from forge.api.models import (
    RunSummaryResponse,
    RunStatusResponse,
    ChatTurnResponse,
    HealthResponse,
)
from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus

client = TestClient(app)
WEB_DIR = Path("web")


class _OfflineMockLLMClient(BaseLLMClient):
    """Deterministic offline BaseLLMClient stub for frontend-backend contract tests."""

    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        return (
            '{\n'
            '  "response": "Full-time employees are entitled to 18 days of paid annual leave per calendar year.",\n'
            '  "citations": [{"filename": "annual_leave_policy.txt", "chunk_id": "doc_annual_leave_70a934_c0000", "excerpt": "18 days of paid annual leave"}],\n'
            '  "refusal": false\n'
            '}'
        )

    async def check_health(self) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_name="OfflineMock",
            configured_model="offline-mock",
            status=ProviderStatus.ONLINE,
        )


def test_nextjs_build_artifacts_exist():
    """Verify Next.js production build succeeded and generated build artifacts."""
    next_dist = WEB_DIR / ".next"
    assert next_dist.exists(), "Expected web/.next build directory to exist"
    
    server_app = next_dist / "server" / "app"
    assert server_app.exists(), "Expected server/app to exist in .next"

    package_json = WEB_DIR / "package.json"
    assert package_json.exists()
    with open(package_json, "r", encoding="utf-8") as f:
        pkg = json.load(f)
    assert pkg["name"] == "forgeai-reviewer-dashboard"


def test_frontend_api_schema_contract():
    """Verify frontend TypeScript API contracts match FastAPI Pydantic schemas."""
    api_ts = WEB_DIR / "src" / "lib" / "api.ts"
    assert api_ts.exists()
    with open(api_ts, "r", encoding="utf-8") as f:
        ts_code = f.read()

    # Verify model field parity
    for field in ["run_id", "status", "dev_pass_rate", "held_out_pass_rate"]:
        assert field in ts_code, f"Field '{field}' missing in frontend api.ts"

    for field in ["response", "citations", "refusal", "latency_ms"]:
        assert field in ts_code, f"Field '{field}' missing in frontend api.ts"

    # Verify all endpoint routes match
    for route in ["/health", "/runs", "/runs/", "/manifest", "/groundability", "/agent", "/evaluation", "/report", "/chat"]:
        assert route in ts_code, f"Route '{route}' missing in frontend api.ts"


def test_frontend_can_consume_real_backend(monkeypatch):
    """Verify backend endpoints return data compatible with frontend components without live LLM calls."""
    outbound_calls = []

    async def _fail_on_network(*args, **kwargs):
        outbound_calls.append((args, kwargs))
        raise AssertionError("Unexpected outbound HTTP call during offline contract test")

    # 1. Health check
    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    health_data = res_health.json()
    assert health_data["status"] == "online"

    # 2. Runs list
    res_runs = client.get("/api/runs")
    assert res_runs.status_code == 200
    runs = res_runs.json()
    assert len(runs) >= 2
    for r in runs:
        # Validate against Pydantic schema
        validated = RunSummaryResponse(**r)
        assert validated.run_id

    # 3. Demo A details
    res_status = client.get("/api/runs/demo_a_hr_policy")
    assert res_status.status_code == 200
    status_obj = RunStatusResponse(**res_status.json())
    assert status_obj.run_id == "demo_a_hr_policy"

    # 4. Chat turn schema compatibility (mocked BaseLLMClient; no network calls)
    chat._runner_cache.clear()
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: _OfflineMockLLMClient())
    monkeypatch.setattr(httpx.AsyncClient, "post", _fail_on_network)
    try:
        res_chat = client.post(
            "/api/runs/demo_a_hr_policy/chat",
            json={"query": "What is the annual leave policy for full-time employees?"},
        )
        assert res_chat.status_code == 200
        chat_obj = ChatTurnResponse(**res_chat.json())
        assert len(chat_obj.response) > 0
        assert len(chat_obj.citations) > 0
        assert outbound_calls == []
    finally:
        chat._runner_cache.clear()


def test_frontend_run_launcher_supports_nemotron_and_ollama():
    """Verify Next.js RunLauncher defaults to NVIDIA Nemotron and avoids hardcoded ollama provider."""
    launcher_path = WEB_DIR / "src" / "components" / "runs" / "run-launcher.tsx"
    assert launcher_path.exists()
    src = launcher_path.read_text(encoding="utf-8")
    assert "nvidia/nemotron-3.5-lightning-30b-a3b" in src
    assert 'provider: "nemotron"' in src
    assert 'provider: "ollama"' in src
    assert 'formData.append("model_provider", "ollama")' not in src
