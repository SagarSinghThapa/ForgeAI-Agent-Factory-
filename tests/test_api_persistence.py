"""Persistence, startup recovery, cancellation race, and durable chat tests (Plan 12-01)."""

import asyncio
import json
from fastapi.testclient import TestClient
import pytest

from forge.api import manager as api_manager
from forge.api.app import app
from forge.api.persistence import PersistenceStore
from forge.api.routes import chat as chat_routes
from forge.core.errors import ConcurrencyError
from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus


class _StubLLM(BaseLLMClient):
    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        return (
            '{"response": "Full-time staff accrue 18 days annual leave.", '
            '"citations": [{"filename": "annual_leave_policy.txt", '
            '"chunk_id": "doc_annual_leave_70a934_c0000", '
            '"excerpt": "18 days of paid annual leave"}], "refusal": false}'
        )

    async def check_health(self) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_name="StubLLM",
            configured_model="stub",
            status=ProviderStatus.ONLINE,
        )


@pytest.mark.asyncio
async def test_startup_reconciliation_recovers_interrupted_runs_without_trusting_pid(tmp_path, monkeypatch):
    """Simulate process crash leaving SQLite 'running' + live-looking PID .factory.lock and verify startup recovery."""
    import os

    runs_root = tmp_path / "runs"
    drafts_root = tmp_path / "drafts"
    db_file = tmp_path / "forge_test.db"
    runs_root.mkdir()
    drafts_root.mkdir()

    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(api_manager, "DRAFTS_DIR", drafts_root)
    monkeypatch.setattr(api_manager, "DEMO_DIR", tmp_path / "demos")
    monkeypatch.setattr(api_manager, "resolve_llm_client", lambda *args, **kwargs: _StubLLM())

    # Simulate previous worker leaving run in 'running' state + stale .factory.lock with current OS PID
    run_dir = runs_root / "crashed_run_01"
    (run_dir / "documents").mkdir(parents=True)
    (run_dir / "checkpoints").mkdir(parents=True)
    (run_dir / "BRIEF.md").write_text("Test brief for interrupted run recovery.", encoding="utf-8")
    (run_dir / "documents" / "rules.txt").write_text("Rule 1: sample content.", encoding="utf-8")
    (run_dir / "checkpoints" / "stage_01_ingestion.json").write_text(
        json.dumps({"run_id": "crashed_run_01", "stage_index": 1, "stage": "ingestion", "telemetry": {"stage": "ingestion", "stage_index": 1, "start_time": "2026-01-01T00:00:00Z", "end_time": "2026-01-01T00:00:01Z", "duration_ms": 10.0}}),
        encoding="utf-8",
    )
    (run_dir / ".factory.lock").write_text(
        json.dumps({"pid": os.getpid(), "run_id": "crashed_run_01"}), encoding="utf-8"
    )
    (run_dir / "run_status.json").write_text(
        json.dumps({
            "run_id": "crashed_run_01",
            "status": "running",
            "worker_instance_id": "dead_worker_99",
            "model_provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
        }),
        encoding="utf-8",
    )

    store1 = PersistenceStore(db_path=db_file)
    store1.upsert_run(
        run_id="crashed_run_01",
        status="running",
        worker_instance_id="dead_worker_99",
        model_provider="nemotron",
        model_name="nvidia/nemotron-3.5-lightning-30b-a3b",
    )

    # New server boot creates fresh RunExecutionManager with new worker_instance_id
    mgr2 = api_manager.RunExecutionManager(persistence=PersistenceStore(db_path=db_file))
    rec = mgr2.reconcile_startup_state()
    assert "crashed_run_01" in rec["reconciled_runs"]
    assert not (run_dir / ".factory.lock").exists()

    st = mgr2.get_run_status("crashed_run_01")
    assert st is not None
    assert st.status == "interrupted"
    assert store1.get_run("crashed_run_01")["status"] == "interrupted"

    # Verify resume_run succeeds after startup reconciliation
    class FakeResumeOrchestrator:
        def __init__(self, config, run_id, llm_client=None):
            self.stage_telemetries = []

        async def resume(self):
            return None

    monkeypatch.setattr(api_manager, "AgentFactoryOrchestrator", FakeResumeOrchestrator)
    resumed = await mgr2.resume_run("crashed_run_01")
    assert resumed.status == "running"
    await mgr2.active_runs["crashed_run_01"]["task"]
    assert mgr2.persistence.get_run("crashed_run_01")["status"] == "completed"


@pytest.mark.asyncio
async def test_cancel_run_and_race_protection(tmp_path, monkeypatch):
    """Verify POST/manager cancel cleanly aborts an active run and rejects double cancel."""
    runs_root = tmp_path / "runs"
    drafts_root = tmp_path / "drafts"
    db_file = tmp_path / "forge_cancel.db"
    runs_root.mkdir()
    drafts_root.mkdir()

    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(api_manager, "DRAFTS_DIR", drafts_root)
    monkeypatch.setattr(api_manager, "resolve_llm_client", lambda *args, **kwargs: _StubLLM())

    started_evt = asyncio.Event()

    class SlowOrchestrator:
        def __init__(self, config, run_id, llm_client=None):
            self.stage_telemetries = []

        async def run(self):
            started_evt.set()
            await asyncio.sleep(10)

    monkeypatch.setattr(api_manager, "AgentFactoryOrchestrator", SlowOrchestrator)

    mgr = api_manager.RunExecutionManager(persistence=PersistenceStore(db_path=db_file))
    await mgr.start_run(
        run_id="slow_cancel_run",
        brief="Brief for cancellation and race protection test.",
        documents=[("rules.txt", b"Policy text for cancellation test.")],
    )
    await started_evt.wait()

    cancelled_status = await mgr.cancel_run("slow_cancel_run")
    assert cancelled_status.status == "cancelled"
    assert mgr.persistence.get_run("slow_cancel_run")["status"] == "cancelled"

    # Cancelling again must raise ConcurrencyError (409 on API route)
    with pytest.raises(ConcurrencyError):
        await mgr.cancel_run("slow_cancel_run")


def test_chat_transcript_persists_across_runner_cache_clear(tmp_path, monkeypatch):
    """Verify chat turns persist in SQLite across simulated backend restart (_runner_cache wipe)."""
    db_file = tmp_path / "forge_chat.db"
    test_store = PersistenceStore(db_path=db_file)
    monkeypatch.setattr(api_manager.execution_manager, "persistence", test_store)
    monkeypatch.setattr(chat_routes, "get_active_llm_client", lambda *args, **kwargs: _StubLLM())
    chat_routes._runner_cache.clear()

    with TestClient(app) as client:
        res1 = client.post(
            "/api/runs/demo_a_hr_policy/chat",
            json={"query": "What is the annual leave allowance?", "conversation_id": "conv_restart_1"},
        )
        assert res1.status_code == 200
        assert "18 days" in res1.json()["response"]

        # Simulate server restart by clearing in-memory runner cache and swapping fresh PersistenceStore
        chat_routes._runner_cache.clear()
        monkeypatch.setattr(api_manager.execution_manager, "persistence", PersistenceStore(db_path=db_file))

        hist_res = client.get("/api/runs/demo_a_hr_policy/chat?conversation_id=conv_restart_1")
        assert hist_res.status_code == 200
        messages = hist_res.json()["messages"]
        assert len(messages) == 2
        assert messages[0]["sender"] == "user"
        assert messages[1]["sender"] == "assistant"
        assert len(messages[1]["citations"]) >= 1

        # Second turn rebuilds runner cleanly with hydrated history
        res2 = client.post(
            "/api/runs/demo_a_hr_policy/chat",
            json={"query": "Can you repeat the annual leave days?", "conversation_id": "conv_restart_1"},
        )
        assert res2.status_code == 200
        assert len(client.get("/api/runs/demo_a_hr_policy/chat?conversation_id=conv_restart_1").json()["messages"]) == 4


def test_can_resume_flag_requires_existing_checkpoints(tmp_path, monkeypatch):
    """Verify RunStatusResponse.can_resume is False for pre-checkpoint failures and True once checkpoints exist."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr(api_manager, "RUNS_DIR", runs_root)
    monkeypatch.setattr(api_manager, "DEMO_DIR", tmp_path / "demos")

    pre_fail_dir = runs_root / "failed_before_stage1"
    pre_fail_dir.mkdir()
    (pre_fail_dir / "run_status.json").write_text(
        json.dumps({"run_id": "failed_before_stage1", "status": "failed", "error": "SameFileError"}),
        encoding="utf-8",
    )

    chk_fail_dir = runs_root / "failed_after_stage1"
    (chk_fail_dir / "checkpoints").mkdir(parents=True)
    (chk_fail_dir / "run_status.json").write_text(
        json.dumps({"run_id": "failed_after_stage1", "status": "failed", "error": "Timeout"}),
        encoding="utf-8",
    )
    (chk_fail_dir / "checkpoints" / "stage_01_ingestion.json").write_text(
        json.dumps({"run_id": "failed_after_stage1", "stage_index": 1, "stage": "ingestion", "telemetry": {"stage": "ingestion", "stage_index": 1}}),
        encoding="utf-8",
    )

    mgr = api_manager.RunExecutionManager(persistence=PersistenceStore(db_path=tmp_path / "resume_flag.db"))
    st_pre = mgr.get_run_status("failed_before_stage1")
    st_chk = mgr.get_run_status("failed_after_stage1")
    assert st_pre is not None and st_pre.can_resume is False
    assert st_chk is not None and st_chk.can_resume is True
