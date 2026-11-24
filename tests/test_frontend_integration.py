"""Automated frontend integration and contract validation tests."""

import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from forge.api.app import app
from forge.api.models import (
    RunSummaryResponse,
    RunStatusResponse,
    ChatTurnResponse,
    HealthResponse,
)

client = TestClient(app)
WEB_DIR = Path("web")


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


def test_frontend_can_consume_real_backend():
    """Verify backend endpoints return data compatible with frontend components."""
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

    # 4. Chat turn schema compatibility
    res_chat = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the annual leave policy for full-time employees?"},
    )
    assert res_chat.status_code == 200
    chat_obj = ChatTurnResponse(**res_chat.json())
    assert len(chat_obj.response) > 0
    assert len(chat_obj.citations) > 0
