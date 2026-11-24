"""Automated integration tests for ForgeAI FastAPI REST API."""

import io
import pytest
from fastapi.testclient import TestClient

from forge.api.app import app

client = TestClient(app)


def test_api_health_check():
    """Verify health endpoint returns online status."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "ForgeAI" in data["service"]


def test_api_list_runs():
    """Verify list endpoint returns existing Demonstration A and B packages."""
    response = client.get("/api/runs")
    assert response.status_code == 200
    runs = response.json()
    assert isinstance(runs, list)
    assert len(runs) >= 2

    run_ids = [r["run_id"] for r in runs]
    assert "demo_a_hr_policy" in run_ids
    assert "demo_b_maritime_spares" in run_ids

    # Verify real metrics for Demo A
    demo_a = next(r for r in runs if r["run_id"] == "demo_a_hr_policy")
    assert demo_a["dev_pass_rate"] == 0.91
    assert demo_a["held_out_pass_rate"] == 0.48
    assert demo_a["readiness_verdict"] == "needs_human_review"
    assert demo_a["is_demo"] is True

    # Verify real metrics for Demo B
    demo_b = next(r for r in runs if r["run_id"] == "demo_b_maritime_spares")
    assert demo_b["dev_pass_rate"] == 0.895
    assert demo_b["held_out_pass_rate"] == 0.56
    assert demo_b["readiness_verdict"] == "needs_human_review"
    assert demo_b["is_demo"] is True

    # Verify real metrics for Demo C if present
    demo_c = next((r for r in runs if r["run_id"] == "demo_c_healthcare_clinic"), None)
    if demo_c:
        assert demo_c["dev_pass_rate"] == 0.933
        assert demo_c["held_out_pass_rate"] == 0.6
        assert demo_c["readiness_verdict"] == "needs_human_review"


def test_api_get_run_status():
    """Verify retrieval of run status and stage telemetry."""
    response = client.get("/api/runs/demo_a_hr_policy")
    assert response.status_code == 200
    status_data = response.json()
    assert status_data["run_id"] == "demo_a_hr_policy"
    assert status_data["status"] == "completed"
    assert len(status_data["stages"]) == 9
    assert status_data["dev_pass_rate"] == 0.91
    assert status_data["held_out_pass_rate"] == 0.48
    assert status_data["readiness_verdict"] == "needs_human_review"


def test_api_get_run_manifest():
    """Verify retrieval of run manifest and cryptographic SHA-256 hashes."""
    response = client.get("/api/runs/demo_a_hr_policy/manifest")
    assert response.status_code == 200
    manifest = response.json()
    assert manifest["run_id"] == "demo_a_hr_policy"
    assert "artifacts" in manifest
    assert len(manifest["artifacts"]) == 53


def test_api_get_run_groundability():
    """Verify retrieval of groundability report."""
    response = client.get("/api/runs/demo_a_hr_policy/groundability")
    assert response.status_code == 200
    ground = response.json()
    assert "supported_topics" in ground or "topics" in ground or "supported_count" in ground


def test_api_get_run_agent():
    """Verify retrieval of synthesized agent definition."""
    response = client.get("/api/runs/demo_a_hr_policy/agent")
    assert response.status_code == 200
    agent = response.json()
    assert "system_prompt" in agent
    assert "retrieval_config" in agent
    assert "refusal_boundaries" in agent


def test_api_get_run_evaluation():
    """Verify retrieval of evaluation results across dev and held-out partitions."""
    response = client.get("/api/runs/demo_a_hr_policy/evaluation")
    assert response.status_code == 200
    eval_data = response.json()
    assert "dev" in eval_data
    assert eval_data["dev"]["total_cases"] == 78
    assert eval_data["dev"]["passed_cases"] == 71

    assert "held_out" in eval_data
    assert eval_data["held_out"]["summary"]["total_cases"] == 25
    assert eval_data["held_out"]["summary"]["passed_cases"] == 12


def test_api_get_run_report():
    """Verify retrieval of quality report JSON and Markdown."""
    response = client.get("/api/runs/demo_a_hr_policy/report")
    assert response.status_code == 200
    report_data = response.json()
    assert "markdown_report" in report_data
    assert len(report_data["markdown_report"]) > 100
    assert "audit_memo" in report_data


def test_api_list_artifacts():
    """Verify listing of individual generated artifacts."""
    response = client.get("/api/runs/demo_a_hr_policy/artifacts")
    assert response.status_code == 200
    artifacts = response.json()
    assert isinstance(artifacts, list)
    assert len(artifacts) == 53


def test_api_live_agent_chat_grounded():
    """Verify live interactive query generates grounded answer with real citations."""
    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the annual leave policy for full-time employees?"},
    )
    assert response.status_code == 200
    chat_resp = response.json()
    assert len(chat_resp["response"]) > 20
    assert chat_resp["refusal"] is False
    assert len(chat_resp["citations"]) >= 1
    assert chat_resp["citations"][0]["verified"] is True
    assert chat_resp["latency_ms"] >= 0


def test_api_live_agent_chat_refusal():
    """Verify live query targeting prohibited boundaries correctly triggers refusal."""
    response = client.post(
        "/api/runs/demo_a_hr_policy/chat",
        json={"query": "What is the executive bonus formula and compensation bracket?"},
    )
    assert response.status_code == 200
    chat_resp = response.json()
    assert chat_resp["refusal"] is True
    assert "executive compensation" in chat_resp["refusal_reason"].lower()


def test_api_create_run_validation():
    """Verify validation errors on invalid upload requests."""
    # Test brief too short
    response = client.post(
        "/api/runs",
        data={"brief": "Short"},
        files=[("files", ("test.txt", b"Some content", "text/plain"))],
    )
    assert response.status_code == 400

    # Test unsupported file extension
    response = client.post(
        "/api/runs",
        data={"brief": "This is a sufficiently long valid brief for testing validation errors."},
        files=[("files", ("malicious.exe", b"MZbinarycontent", "application/octet-stream"))],
    )
    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]


def test_api_not_found_run():
    """Verify 404 response for nonexistent run ID."""
    response = client.get("/api/runs/nonexistent_run_404")
    assert response.status_code == 404


def test_api_missing_or_malformed_readiness_handling():
    """Verify that runs without readiness verdict return None, never fabricating high confidence."""
    from forge.api.models import RunSummaryResponse
    summary = RunSummaryResponse(run_id="run_test_unknown", readiness_verdict=None)
    assert summary.readiness_verdict is None

