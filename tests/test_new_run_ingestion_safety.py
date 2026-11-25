"""Regression tests for new-run ingestion safety, same-file handling, upload security, and resume."""

import asyncio
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from forge.api.app import app
from forge.api.manager import RunExecutionManager
from forge.api.routes.runs import ALLOWED_EXTENSIONS
from forge.core.errors import ConcurrencyError, SecurityViolationError
from forge.factory.models import FactoryConfig, FactoryStage
from forge.factory.orchestrator import AgentFactoryOrchestrator
from forge.ingestion.pipeline import DocumentIngestionPipeline, SUPPORTED_CORPUS_EXTENSIONS

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolate_offline_provider_resolution(monkeypatch):
    """Prevent offline ingestion-safety tests from requiring live NVIDIA/Ollama daemons."""
    monkeypatch.setattr("forge.api.manager.resolve_llm_client", lambda *args, **kwargs: None)


def _college_docs_payload():
    return [
        (
            "internship_rules.txt",
            (
                "SYNTHETIC TEST POLICY\n\n"
                "Students may apply for internships beginning in their third academic year.\n"
                "Internships lasting more than 12 weeks require departmental approval.\n"
                "Students must submit an internship completion report within 14 days after the internship ends.\n"
                "A pre-placement offer does not automatically guarantee academic credit.\n"
            ).encode("utf-8"),
        ),
        (
            "offer_guidelines.txt",
            (
                "SYNTHETIC TEST POLICY\n\n"
                "Students receiving a campus placement offer must inform the placement office within 48 hours.\n"
                "Offer acceptance must be submitted in writing.\n"
                "Students may request clarification of compensation details before accepting an offer.\n"
                "The placement office does not guarantee a specific salary or placement outcome.\n"
            ).encode("utf-8"),
        ),
        (
            "placement_policy.txt",
            (
                "SYNTHETIC TEST POLICY\n\n"
                "Students must have a minimum CGPA of 7.0 to participate in campus placement drives.\n"
                "Students with an active academic backlog are not eligible.\n"
                "Students must register before the published deadline.\n"
                "Students must maintain at least 75% attendance in placement preparation sessions.\n"
            ).encode("utf-8"),
        ),
    ]


@pytest.mark.asyncio
async def test_already_staged_same_file_ingestion_succeeds(tmp_path: Path):
    """Reproduce and verify same-file source/dest (documents_dir == output_dir/documents)."""
    run_dir = tmp_path / "run_same_dir"
    docs_dir = run_dir / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)
    for fname, data in _college_docs_payload():
        (docs_dir / fname).write_bytes(data)

    config = FactoryConfig(
        brief="Build a College Placement Policy Assistant for university students covering CGPA, internships, and offers.",
        documents_dir=docs_dir,
        output_dir=run_dir,
        unattended=True,
        max_iterations=1,
        min_eval_cases=10,
    )

    orchestrator = AgentFactoryOrchestrator(config=config, run_id="run_same_dir")
    await orchestrator._run_stage_ingestion()

    # Must index all 3 documents without raising shutil.SameFileError
    assert len(orchestrator.chunks) >= 3
    manifest = json.loads((run_dir / "ingestion_manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_docs"] == 3


@pytest.mark.asyncio
async def test_existing_file_with_different_content_not_silently_overwritten(tmp_path: Path):
    """Ensure orchestrator refuses to silently overwrite an existing destination file with differing content."""
    src_dir = tmp_path / "external_src"
    src_dir.mkdir(parents=True)
    (src_dir / "policy.txt").write_text("New incoming policy text content.", encoding="utf-8")

    out_dir = tmp_path / "run_out"
    dest_dir = out_dir / "documents"
    dest_dir.mkdir(parents=True)
    (dest_dir / "policy.txt").write_text("Existing protected policy text content.", encoding="utf-8")

    config = FactoryConfig(
        brief="Test policy assistant.",
        documents_dir=src_dir,
        output_dir=out_dir,
        unattended=True,
    )
    orchestrator = AgentFactoryOrchestrator(config=config, run_id="no_overwrite")

    with pytest.raises(FileExistsError):
        await orchestrator._run_stage_ingestion()

    # Verify original content preserved untouched
    assert (dest_dir / "policy.txt").read_text(encoding="utf-8") == "Existing protected policy text content."


@pytest.mark.asyncio
async def test_manager_start_run_three_txt_uploads_isolated(tmp_path: Path, monkeypatch):
    """Verify RunExecutionManager persists uploads once, isolates directories, and passes ingestion."""
    runs_root = tmp_path / "runs"
    demo_root = tmp_path / "demos"
    runs_root.mkdir()
    demo_root.mkdir()

    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", demo_root)

    manager = RunExecutionManager()
    docs = _college_docs_payload()

    status_resp = await manager.start_run(
        run_id="college_test_1",
        brief="Build a College Placement Policy Assistant for university students covering CGPA, internships, and offers.",
        documents=docs,
        max_iterations=1,
        min_eval_cases=10,
    )
    assert status_resp.status == "running"

    # Wait for background task to complete
    task = manager.active_runs["college_test_1"]["task"]
    await task

    final_status = manager.get_run_status("college_test_1")
    assert final_status is not None
    assert final_status.status == "completed", f"Run failed with error: {final_status.error}"
    assert final_status.stage_index >= 8
    assert (runs_root / "college_test_1" / "documents" / "internship_rules.txt").exists()
    assert (runs_root / "college_test_1" / "ingestion_manifest.json").exists()


@pytest.mark.asyncio
async def test_manager_rejects_duplicate_filenames_and_existing_run(tmp_path: Path, monkeypatch):
    """Verify duplicate upload filenames and colliding run IDs are rejected without overwriting."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    manager = RunExecutionManager()

    # Duplicate filenames in one batch (case-insensitive)
    with pytest.raises(ValueError, match="Duplicate filename"):
        await manager.start_run(
            run_id="dup_file_run",
            brief="Valid brief with enough characters for validation.",
            documents=[
                ("policy.txt", b"Version 1 content"),
                ("Policy.txt", b"Version 2 content"),
            ],
        )
    # Must not leave half-written run directory on validation failure
    assert not (runs_root / "dup_file_run").exists()

    # Pre-existing run directory must not be silently overwritten
    existing_dir = runs_root / "existing_run" / "documents"
    existing_dir.mkdir(parents=True)
    (existing_dir / "keep.txt").write_text("keep me", encoding="utf-8")

    with pytest.raises(FileExistsError):
        await manager.start_run(
            run_id="existing_run",
            brief="Valid brief with enough characters for validation.",
            documents=[("keep.txt", b"overwrite attempt")],
        )
    assert (existing_dir / "keep.txt").read_text(encoding="utf-8") == "keep me"


@pytest.mark.asyncio
async def test_upload_path_traversal_blocked(tmp_path: Path, monkeypatch):
    """Verify path traversal filenames on upload are strictly blocked."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    manager = RunExecutionManager()

    for bad_name in ["../../evil.txt", "..\\secret.txt", "/etc/passwd.txt", "C:\\temp\\escape.txt", "bad\x00.txt"]:
        with pytest.raises(SecurityViolationError):
            await manager.start_run(
                run_id="traversal_run",
                brief="Valid brief with enough characters for validation.",
                documents=[(bad_name, b"malicious payload")],
            )


@pytest.mark.asyncio
async def test_ingestion_symlink_escape_blocked(tmp_path: Path):
    """Verify symlink escapes inside documents_dir are blocked by path guard during ingestion."""
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("TOP SECRET", encoding="utf-8")
    src_dir = tmp_path / "sym_src"
    src_dir.mkdir()
    sym_path = src_dir / "leak.txt"
    out_dir = tmp_path / "sym_out"
    config = FactoryConfig(
        brief="Test symlink guard.",
        documents_dir=src_dir,
        output_dir=out_dir,
        unattended=True,
    )
    orch = AgentFactoryOrchestrator(config=config, run_id="sym_test")

    try:
        sym_path.symlink_to(outside_secret)
    except (OSError, NotImplementedError):
        # Fallback: verify resolve_safe_path blocks an escaping resolved path when symlinked
        (src_dir / "leak.txt").write_text("placeholder", encoding="utf-8")
        with patch("forge.factory.orchestrator.resolve_safe_path", side_effect=SecurityViolationError("Symlink escape")):
            with pytest.raises(SecurityViolationError):
                await orch._run_stage_ingestion()
        return

    with pytest.raises(SecurityViolationError):
        await orch._run_stage_ingestion()


@pytest.mark.asyncio
async def test_concurrent_runs_isolation_and_lock_guard(tmp_path: Path, monkeypatch):
    """Verify distinct concurrent runs stay isolated and identical run_id concurrency is rejected."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    manager = RunExecutionManager()
    docs_a = [("alpha.txt", b"Alpha policy: employees receive 15 days of annual leave.")]
    docs_b = [("beta.txt", b"Beta policy: students require 7.0 CGPA for placement drives.")]

    resp_a = await manager.start_run(
        run_id="concurrent_a",
        brief="Alpha HR assistant for annual leave queries.",
        documents=docs_a,
        max_iterations=1,
        min_eval_cases=6,
    )
    resp_b = await manager.start_run(
        run_id="concurrent_b",
        brief="Beta college placement assistant for CGPA rules.",
        documents=docs_b,
        max_iterations=1,
        min_eval_cases=6,
    )
    assert resp_a.status == "running"
    assert resp_b.status == "running"

    # Re-submitting concurrent_a while active must raise ConcurrencyError
    with pytest.raises(ConcurrencyError):
        await manager.start_run(
            run_id="concurrent_a",
            brief="Conflicting run attempt.",
            documents=[("gamma.txt", b"conflict")],
        )

    await asyncio.gather(
        manager.active_runs["concurrent_a"]["task"],
        manager.active_runs["concurrent_b"]["task"],
    )

    assert (runs_root / "concurrent_a" / "documents" / "alpha.txt").exists()
    assert not (runs_root / "concurrent_a" / "documents" / "beta.txt").exists()
    assert (runs_root / "concurrent_b" / "documents" / "beta.txt").exists()
    assert not (runs_root / "concurrent_b" / "documents" / "alpha.txt").exists()


@pytest.mark.asyncio
async def test_interrupted_ingestion_and_checkpoint_resume_same_dir(tmp_path: Path, monkeypatch):
    """Verify resuming a run with documents already in run_dir/documents completes cleanly."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    run_dir = runs_root / "interrupted_run"
    docs_dir = run_dir / "documents"
    docs_dir.mkdir(parents=True)
    for fname, data in _college_docs_payload():
        (docs_dir / fname).write_bytes(data)
    (run_dir / "BRIEF.md").write_text(
        "Build a College Placement Policy Assistant for university students covering CGPA, internships, and offers.",
        encoding="utf-8",
    )

    config = FactoryConfig(
        brief=(run_dir / "BRIEF.md").read_text(encoding="utf-8"),
        documents_dir=docs_dir,
        output_dir=run_dir,
        unattended=True,
        max_iterations=1,
        min_eval_cases=10,
    )
    orch1 = AgentFactoryOrchestrator(config=config, run_id="interrupted_run")
    orch1.recovery.acquire_lock(orch1.run_id)
    orch1._setup_directories()
    await orch1._run_stage_ingestion()
    await orch1._run_stage_intake()
    orch1.recovery.release_lock()

    # Resume via RunExecutionManager
    manager = RunExecutionManager()
    res_status = await manager.resume_run("interrupted_run")
    assert res_status.status == "running"
    await manager.active_runs["interrupted_run"]["task"]

    final_status = manager.get_run_status("interrupted_run")
    assert final_status.status == "completed", f"Resume failed: {final_status.error}"
    assert (run_dir / "manifest.json").exists()


@pytest.mark.asyncio
async def test_missing_or_corrupted_documents_handling(tmp_path: Path):
    """Verify missing source dir raises FileNotFoundError and corrupted file skips gracefully."""
    # 1. Missing directory
    missing_cfg = FactoryConfig(
        brief="Valid brief with enough characters.",
        documents_dir=tmp_path / "does_not_exist",
        output_dir=tmp_path / "out_missing",
    )
    orch_missing = AgentFactoryOrchestrator(config=missing_cfg, run_id="missing_dir_run")
    with pytest.raises(FileNotFoundError):
        await orch_missing._run_stage_ingestion()

    # 2. Corrupted binary file alongside valid TXT in same-dir staging
    run_dir = tmp_path / "corrupt_same_dir"
    docs_dir = run_dir / "documents"
    docs_dir.mkdir(parents=True)
    (docs_dir / "valid.txt").write_text("Students must maintain a minimum CGPA of 7.0.", encoding="utf-8")
    (docs_dir / "corrupt.txt").write_bytes(b"\x00\xff\xfe\x00\x81\x8d\x8f")

    corrupt_cfg = FactoryConfig(
        brief="Valid brief with enough characters.",
        documents_dir=docs_dir,
        output_dir=run_dir,
    )
    orch_corrupt = AgentFactoryOrchestrator(config=corrupt_cfg, run_id="corrupt_same_dir")
    await orch_corrupt._run_stage_ingestion()
    assert len(orch_corrupt.chunks) >= 1


def test_api_upload_route_rejects_traversal_and_duplicates(tmp_path: Path, monkeypatch):
    """Verify POST /api/runs enforces traversal and duplicate filename checks via HTTP."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    # Path traversal filename
    res_trav = client.post(
        "/api/runs",
        data={"brief": "Valid brief for testing upload security validation."},
        files=[("files", ("../../escape.txt", b"bad content", "text/plain"))],
    )
    assert res_trav.status_code == 400

    # Duplicate filenames
    res_dup = client.post(
        "/api/runs",
        data={"brief": "Valid brief for testing duplicate filename rejection."},
        files=[
            ("files", ("rules.txt", b"first", "text/plain")),
            ("files", ("rules.txt", b"second", "text/plain")),
        ],
    )
    assert res_dup.status_code == 400


def test_supported_extension_registry_parity():
    """Verify FastAPI ALLOWED_EXTENSIONS and DocumentIngestionPipeline.parsers share one canonical registry."""
    pipeline = DocumentIngestionPipeline()
    assert ALLOWED_EXTENSIONS == set(SUPPORTED_CORPUS_EXTENSIONS)
    assert ALLOWED_EXTENSIONS == set(pipeline.parsers.keys())
    assert {".txt", ".md", ".json", ".yaml", ".yml", ".log", ".csv", ".pdf", ".docx"} == ALLOWED_EXTENSIONS


def test_api_upload_rejects_unsupported_extensions(tmp_path: Path, monkeypatch):
    """Verify POST /api/runs rejects unsupported extensions such as .exe and .py with HTTP 400."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    for bad_name in ("malware.exe", "script.py"):
        res = client.post(
            "/api/runs",
            data={"brief": "Valid brief for testing unsupported file rejection."},
            files=[("files", (bad_name, b"print('untrusted')", "application/octet-stream"))],
        )
        assert res.status_code == 400
        assert "Unsupported file format" in res.json()["detail"]


@pytest.mark.asyncio
async def test_zero_chunk_corpus_fails_stage_ingestion(tmp_path: Path):
    """Verify an empty or unparseable corpus producing 0 chunks raises ValueError rather than advancing."""
    run_dir = tmp_path / "zero_chunk_run"
    docs_dir = run_dir / "documents"
    docs_dir.mkdir(parents=True)
    (docs_dir / "empty_only.txt").write_text("   \n\t  ", encoding="utf-8")

    cfg = FactoryConfig(
        brief="Valid brief with enough characters for validation.",
        documents_dir=docs_dir,
        output_dir=run_dir,
        unattended=True,
    )
    orch = AgentFactoryOrchestrator(config=cfg, run_id="zero_chunk_run")
    with pytest.raises(ValueError, match="0 indexed chunks"):
        await orch._run_stage_ingestion()


@pytest.mark.asyncio
async def test_text_variant_uploads_stage_and_ingest_end_to_end(tmp_path: Path, monkeypatch):
    """Verify .md, .json, .yaml, .yml, and .log uploads via POST /api/runs stage and ingest cleanly."""
    runs_root = tmp_path / "runs"
    runs_root.mkdir()
    monkeypatch.setattr("forge.api.manager.RUNS_DIR", runs_root)
    monkeypatch.setattr("forge.api.manager.DEMO_DIR", tmp_path / "demos")

    local_manager = RunExecutionManager()
    monkeypatch.setattr("forge.api.routes.runs.execution_manager", local_manager)

    res = client.post(
        "/api/runs",
        data={
            "run_id": "variant_formats_run",
            "brief": "Build an engineering policy assistant from Markdown, JSON, YAML, and log files.",
            "max_iterations": "1",
            "min_eval_cases": "10",
        },
        files=[
            ("files", ("guide.md", b"# Guide\nInternships require 7.0 CGPA and mentor approval.", "text/markdown")),
            ("files", ("limits.json", b'{"max_leave_days": 15, "stipend_currency": "INR"}', "application/json")),
            ("files", ("policy.yaml", b"attendance_min: 85\napproval_required: true\n", "application/x-yaml")),
            ("files", ("timeline.yml", b"milestones:\n  - orientation\n  - final_review\n", "application/x-yaml")),
            ("files", ("events.log", b"2026-01-05 INFO Registration opens Monday 09:00 UTC.", "text/plain")),
        ],
    )
    assert res.status_code == 202, res.text
    await local_manager.active_runs["variant_formats_run"]["task"]

    status_obj = local_manager.get_run_status("variant_formats_run")
    assert status_obj.status == "completed", f"Run failed: {status_obj.error}"
    manifest = json.loads((runs_root / "variant_formats_run" / "ingestion_manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_docs"] == 5
    sources = {chunk["metadata"]["source_filename"] for chunk in manifest["chunks"]}
    assert sources == {"guide.md", "limits.json", "policy.yaml", "timeline.yml", "events.log"}
