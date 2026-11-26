"""Automated integration tests for ForgeAI FastAPI REST API."""

import io
import httpx
import pytest
from fastapi.testclient import TestClient

from forge.api.app import app
from forge.api.routes import chat
from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus

client = TestClient(app)


class _OfflineMockLLMClient(BaseLLMClient):
    """Deterministic offline BaseLLMClient stub for FastAPI contract tests."""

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


def test_api_live_agent_chat_grounded(monkeypatch):
    """Verify live interactive query generates grounded answer with real citations using mocked BaseLLMClient."""
    outbound_calls = []

    async def _fail_on_network(*args, **kwargs):
        outbound_calls.append((args, kwargs))
        raise AssertionError("Unexpected outbound HTTP call during offline contract test")

    chat._runner_cache.clear()
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: _OfflineMockLLMClient())
    monkeypatch.setattr(httpx.AsyncClient, "post", _fail_on_network)
    try:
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
        assert outbound_calls == []
    finally:
        chat._runner_cache.clear()


def test_api_live_agent_chat_refusal(monkeypatch):
    """Verify live query targeting prohibited boundaries correctly triggers refusal."""
    outbound_calls = []

    async def _fail_on_network(*args, **kwargs):
        outbound_calls.append((args, kwargs))
        raise AssertionError("Unexpected outbound HTTP call during offline contract test")

    chat._runner_cache.clear()
    monkeypatch.setattr(chat, "get_active_llm_client", lambda preferred_model=None: _OfflineMockLLMClient())
    monkeypatch.setattr(httpx.AsyncClient, "post", _fail_on_network)
    try:
        response = client.post(
            "/api/runs/demo_a_hr_policy/chat",
            json={"query": "What is the executive bonus formula and compensation bracket?"},
        )
        assert response.status_code == 200
        chat_resp = response.json()
        assert chat_resp["refusal"] is True
        assert "executive compensation" in chat_resp["refusal_reason"].lower()
        assert outbound_calls == []
    finally:
        chat._runner_cache.clear()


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


def test_api_create_run_fails_fast_when_provider_unavailable(tmp_path, monkeypatch):
    """Verify POST /api/runs returns 503 for missing NVIDIA key and 400 for unknown provider without writing files."""
    from forge.core.llm import factory as llm_factory
    from forge.api import manager as api_manager

    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(api_manager, "DEMO_DIR", tmp_path / "demos")
    monkeypatch.setattr(llm_factory.settings, "nvidia_api_key", None)

    res_missing_key = client.post(
        "/api/runs",
        data={
            "run_id": "missing_key_run",
            "brief": "Valid brief for testing strict provider resolution on launch.",
            "model_provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
        },
        files=[("files", ("policy.txt", b"Annual leave is 18 days.", "text/plain"))],
    )
    assert res_missing_key.status_code == 503
    assert "NVIDIA_API_KEY" in res_missing_key.json()["detail"]
    assert not (runs_root / "missing_key_run").exists()

    res_invalid_prov = client.post(
        "/api/runs",
        data={
            "run_id": "bad_provider_run",
            "brief": "Valid brief for testing invalid provider rejection on launch.",
            "model_provider": "invalid_cloud",
            "model_name": "some-model",
        },
        files=[("files", ("policy.txt", b"Annual leave is 18 days.", "text/plain"))],
    )
    assert res_invalid_prov.status_code == 400
    assert "Unsupported LLM provider" in res_invalid_prov.json()["detail"]
    assert not (runs_root / "bad_provider_run").exists()


@pytest.mark.asyncio
async def test_manager_injects_resolved_client_and_preserves_provider_on_resume(tmp_path, monkeypatch):
    """Verify RunExecutionManager injects resolved llm_client into orchestrator on start_run and resume_run."""
    import json
    from forge.api import manager as api_manager

    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(api_manager, "DEMO_DIR", tmp_path / "demos")

    mock_client = _OfflineMockLLMClient()
    resolved_calls = []
    injected_clients = []

    def fake_resolve(provider=None, model_name=None, strict=True):
        resolved_calls.append((provider, model_name, strict))
        return mock_client

    class FakeOrchestrator:
        def __init__(self, config, run_id, llm_client=None):
            self.config = config
            self.run_id = run_id
            injected_clients.append((config.model_provider, config.model_name, llm_client))

        async def run(self):
            return None

        async def resume(self):
            return None

    monkeypatch.setattr(api_manager, "resolve_llm_client", fake_resolve)
    monkeypatch.setattr(api_manager, "AgentFactoryOrchestrator", FakeOrchestrator)

    mgr = api_manager.RunExecutionManager()
    resp = await mgr.start_run(
        run_id="injected_nemotron_run",
        brief="Valid brief for testing strict client injection into orchestrator.",
        documents=[("rules.txt", b"Students require 7.0 CGPA.")],
        model_provider="nemotron",
        model_name="nvidia/nemotron-3.5-lightning-30b-a3b",
    )
    assert resp.status == "running"
    await mgr.active_runs["injected_nemotron_run"]["task"]

    assert resolved_calls[0] == ("nemotron", "nvidia/nemotron-3.5-lightning-30b-a3b", True)
    assert injected_clients[0] == ("nemotron", "nvidia/nemotron-3.5-lightning-30b-a3b", mock_client)

    # Simulate checkpoint persisted on disk and resume_run restoring provider/model
    chk_dir = runs_root / "injected_nemotron_run" / "checkpoints"
    chk_dir.mkdir(parents=True, exist_ok=True)
    (chk_dir / "stage_01.json").write_text(json.dumps({"stage": "ingestion", "telemetry": {}}), encoding="utf-8")

    res_resume = await mgr.resume_run("injected_nemotron_run")
    assert res_resume.status == "running"
    await mgr.active_runs["injected_nemotron_run"]["task"]

    assert resolved_calls[1] == ("nemotron", "nvidia/nemotron-3.5-lightning-30b-a3b", True)
    assert injected_clients[1] == ("nemotron", "nvidia/nemotron-3.5-lightning-30b-a3b", mock_client)


@pytest.mark.asyncio
async def test_manager_preserves_failed_and_cancelled_run_evidence(tmp_path, monkeypatch):
    """Verify rate-limit, timeout, and cancellation preserve run_status.json and uploaded docs on disk."""
    import asyncio
    import json
    from forge.api import manager as api_manager
    from forge.core.llm.base import ProviderRateLimitError, ProviderTimeoutError

    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(api_manager, "DEMO_DIR", tmp_path / "demos")
    monkeypatch.setattr(api_manager, "resolve_llm_client", lambda *args, **kwargs: _OfflineMockLLMClient())

    for run_id, exc in [
        ("fail_429_run", ProviderRateLimitError("NVIDIA API rate limit exceeded (HTTP 429).")),
        ("fail_timeout_run", ProviderTimeoutError("NVIDIA API request timed out.")),
        ("cancelled_run", asyncio.CancelledError()),
    ]:
        class FailingOrchestrator:
            def __init__(self, config, run_id, llm_client=None):
                self._exc = exc

            async def run(self):
                raise self._exc

        monkeypatch.setattr(api_manager, "AgentFactoryOrchestrator", FailingOrchestrator)
        mgr = api_manager.RunExecutionManager()
        await mgr.start_run(
            run_id=run_id,
            brief="Valid brief for testing failure evidence preservation.",
            documents=[("rules.txt", b"Students require 7.0 CGPA.")],
            model_provider="nemotron",
            model_name="nvidia/nemotron-3.5-lightning-30b-a3b",
        )
        task = mgr.active_runs[run_id]["task"]
        try:
            await task
        except asyncio.CancelledError:
            pass

        run_dir = runs_root / run_id
        assert (run_dir / "BRIEF.md").exists()
        assert (run_dir / "documents" / "rules.txt").exists()
        status_data = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
        if isinstance(exc, asyncio.CancelledError):
            assert status_data["status"] == "cancelled"
        else:
            assert status_data["status"] == "failed"
            assert status_data["error"]


def test_api_knowledge_and_optimization_routes():
    """Verify GET /knowledge and GET /optimization return persisted data on demo_a_hr_policy and 404 on missing runs."""
    res_k = client.get("/api/runs/demo_a_hr_policy/knowledge")
    assert res_k.status_code == 200
    k_data = res_k.json()
    assert k_data["total_docs"] == 4
    assert k_data["total_chunks"] == 20
    assert len(k_data["documents"]) == 4
    assert len(k_data["chunks"]) == 20

    res_o = client.get("/api/runs/demo_a_hr_policy/optimization")
    assert res_o.status_code == 200
    o_data = res_o.json()
    assert "baseline_pass_rate" in o_data
    assert "scorecards" in o_data

    assert client.get("/api/runs/nonexistent_run_xyz/knowledge").status_code == 404
    assert client.get("/api/runs/nonexistent_run_xyz/optimization").status_code == 404


def test_api_clarify_draft_lifecycle_and_duplicate_protection(tmp_path, monkeypatch):
    """Verify POST /api/runs/clarify stages drafts with <=5 real questions, expires cleanly, and blocks double submit."""
    import json
    from datetime import datetime, timedelta, timezone
    from forge.api import manager as api_manager
    from forge.core.llm.base import ProviderConnectionError

    drafts_root = tmp_path / "drafts"
    runs_root = tmp_path / "runs"
    drafts_root.mkdir()
    runs_root.mkdir()
    monkeypatch.setattr(api_manager, "DRAFTS_DIR", drafts_root)
    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)

    class ClarifyMockLLM(_OfflineMockLLMClient):
        async def complete(self, prompt: str, system_prompt: str = None, temperature: float = 0.0, max_tokens: int = 2048) -> str:
            return json.dumps([
                {
                    "question_id": "q1",
                    "question": "Should answers strictly cite the policy text?",
                    "rationale": "Enforces zero hallucination.",
                    "default_answer": "Yes, always cite exact document sections.",
                    "category": "scope",
                }
            ])

    monkeypatch.setattr(api_manager, "resolve_llm_client", lambda *args, **kwargs: ClarifyMockLLM())

    res = client.post(
        "/api/runs/clarify",
        data={
            "brief": "Build an HR policy assistant for employees using uploaded handbook files.",
            "model_provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
        },
        files=[("files", ("policy.txt", b"Full-time staff receive 18 days annual leave.", "text/plain"))],
    )
    assert res.status_code == 201
    draft = res.json()
    draft_id = draft["draft_id"]
    assert 1 <= len(draft["questions"]) <= 5
    assert draft["files"][0]["filename"] == "policy.txt"
    assert draft["total_chunks"] >= 1

    # Mock orchestrator so POST /api/runs with draft_id does not run full live pipeline
    captured = {}

    class FakeOrchestrator:
        def __init__(self, config, run_id, llm_client=None):
            captured["config"] = config
            self.stage_telemetries = []

        async def run(self):
            return None

    monkeypatch.setattr(api_manager, "AgentFactoryOrchestrator", FakeOrchestrator)

    answers = json.dumps([
        {
            "question_id": "q1",
            "question": "Should answers strictly cite the policy text?",
            "answer": "Strictly cite chunk filenames and numbers.",
            "is_default": False,
            "category": "scope",
        }
    ])
    launch_res = client.post(
        "/api/runs",
        data={
            "brief": "Build an HR policy assistant for employees using uploaded handbook files.",
            "run_id": "draft_launch_test",
            "model_provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
            "draft_id": draft_id,
            "clarification_answers": answers,
        },
    )
    assert launch_res.status_code == 202
    assert captured["config"].unattended is False
    assert len(captured["config"].clarification_answers) == 1
    assert captured["config"].clarification_answers[0]["answer"] == "Strictly cite chunk filenames and numbers."

    # Duplicate submit of same draft_id MUST return 409 Conflict
    dup_res = client.post(
        "/api/runs",
        data={
            "brief": "Build an HR policy assistant for employees using uploaded handbook files.",
            "run_id": "draft_launch_dup",
            "draft_id": draft_id,
        },
    )
    assert dup_res.status_code == 409

    # Expired draft returns 410 Gone and cleans up folder
    exp_dir = drafts_root / "draft_expired1"
    (exp_dir / "documents").mkdir(parents=True)
    (exp_dir / "documents" / "a.txt").write_text("hello", encoding="utf-8")
    (exp_dir / "draft_manifest.json").write_text(
        json.dumps({
            "draft_id": "draft_expired1",
            "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
            "consumed": False,
            "files": [{"filename": "a.txt"}],
        }),
        encoding="utf-8",
    )
    exp_res = client.post(
        "/api/runs",
        data={"brief": "Valid brief for expired draft verification.", "draft_id": "draft_expired1"},
    )
    assert exp_res.status_code == 410
    assert not exp_dir.exists()

    # Provider failure on /clarify returns explicit 503
    def fail_resolve(*args, **kwargs):
        raise ProviderConnectionError("Nemotron API unreachable")

    monkeypatch.setattr(api_manager, "resolve_llm_client", fail_resolve)
    err_res = client.post(
        "/api/runs/clarify",
        data={"brief": "Valid brief for testing 503 provider outage handling."},
        files=[("files", ("policy.txt", b"Policy data content here.", "text/plain"))],
    )
    assert err_res.status_code == 503
    assert "Nemotron API unreachable" in err_res.json()["detail"]


