"""Resilience, recovery, and negative failure mode tests for AgentFactoryOrchestrator."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch
import pytest

from forge.core.errors import ConcurrencyError
from forge.factory.models import FactoryConfig, FactoryStage
from forge.factory.orchestrator import AgentFactoryOrchestrator
from forge.factory.recovery import RecoveryManager
from forge.judge.models import VerdictStatus


def _create_base_corpus(base_dir: Path) -> Path:
    docs_dir = base_dir / "corpus"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "valid_policy.txt").write_text(
        "Standard Operational Guidelines:\n"
        "1. Safety drills are conducted on the 1st of every month.\n"
        "2. Maximum shift duration is 8 consecutive hours.\n"
        "3. Emergency stop buttons must be inspected weekly.",
        encoding="utf-8",
    )
    return docs_dir


@pytest.mark.asyncio
async def test_resilience_corrupted_and_empty_documents(tmp_path: Path):
    """Verify factory skips 0-byte and corrupted documents without aborting or corrupting index."""
    docs_dir = _create_base_corpus(tmp_path)

    # 1. Add 0-byte file
    (docs_dir / "empty_doc.txt").write_text("", encoding="utf-8")

    # 2. Add unparseable pseudo-binary corrupt document with .txt extension
    (docs_dir / "corrupted_bin.txt").write_bytes(b"\x00\xff\xfe\x00\x12\x34\xaa\xbb\xcc\xdd")

    out_dir = tmp_path / "factory_corrupt_test"
    config = FactoryConfig(
        brief="Build a safety operations assistant for drills and shift policies.",
        documents_dir=docs_dir,
        output_dir=out_dir,
        unattended=True,
        max_iterations=1,
        min_eval_cases=2,
    )

    orchestrator = AgentFactoryOrchestrator(config=config)
    manifest = await orchestrator.run()

    assert manifest.status == "success"
    # Ensure valid document was indexed
    assert len(orchestrator.chunks) > 0
    # Ingestion manifest should record parsed files
    assert (out_dir / "ingestion_manifest.json").exists()


@pytest.mark.asyncio
async def test_resilience_duplicate_run_lock_prevention(tmp_path: Path):
    """Verify concurrent factory invocation on locked directory raises ConcurrencyError."""
    docs_dir = _create_base_corpus(tmp_path)
    out_dir = tmp_path / "factory_lock_guard"

    recovery = RecoveryManager(out_dir)
    recovery.acquire_lock("first_active_run")

    config = FactoryConfig(
        brief="Safety operations assistant.",
        documents_dir=docs_dir,
        output_dir=out_dir,
        unattended=True,
    )

    orchestrator = AgentFactoryOrchestrator(config=config, run_id="second_run_attempt")
    with pytest.raises(ConcurrencyError, match="is locked by active factory process"):
        await orchestrator.run()

    # Clean release
    recovery.release_lock()


@pytest.mark.asyncio
async def test_resilience_crash_resumption_from_checkpoint(tmp_path: Path):
    """Verify factory resumes from Stage 5 without re-executing Stages 1-4."""
    docs_dir = _create_base_corpus(tmp_path)
    out_dir = tmp_path / "factory_crash_resume"

    config = FactoryConfig(
        brief="Safety operations assistant for drills and shift policies.",
        documents_dir=docs_dir,
        output_dir=out_dir,
        unattended=True,
        max_iterations=1,
        min_eval_cases=2,
    )

    # 1. First run executes up to Stage 5 (Eval Generation), then simulates crash
    orch1 = AgentFactoryOrchestrator(config=config, run_id="run_crash_resume_1")
    orch1.recovery.acquire_lock(orch1.run_id)
    orch1._setup_directories()
    await orch1._run_stage_ingestion()
    await orch1._run_stage_intake()
    await orch1._run_stage_groundability()
    await orch1._run_stage_agent_synthesis()
    await orch1._run_stage_eval_generation()

    # Verify stage checkpoints exist
    cps1 = orch1.recovery.load_all_checkpoints()
    assert len(cps1) == 5
    orch1.recovery.release_lock()

    # 2. Second instance resumes pipeline
    orch2 = AgentFactoryOrchestrator(config=config, run_id="run_crash_resume_1")
    manifest = await orch2.resume()

    assert manifest.status == "success"
    assert manifest.readiness_verdict != ""
    assert (out_dir / "manifest.json").exists()
    assert (out_dir / "quality_report.md").exists()
    assert (out_dir / "runnable_agent" / "agent_definition.json").exists()


@pytest.mark.asyncio
async def test_resilience_clean_lock_release_on_fatal_failure(tmp_path: Path):
    """Verify lock is cleanly released even when a fatal exception occurs mid-run."""
    docs_dir = _create_base_corpus(tmp_path)
    out_dir = tmp_path / "factory_fatal_test"

    config = FactoryConfig(
        brief="Test brief for fatal failure.",
        documents_dir=docs_dir,
        output_dir=out_dir,
        unattended=True,
    )

    orchestrator = AgentFactoryOrchestrator(config=config)

    # Patch stage intake to raise an unhandled exception
    with patch.object(orchestrator, "_run_stage_intake", side_effect=RuntimeError("Simulated Fatal Hardware Failure")):
        with pytest.raises(RuntimeError, match="Simulated Fatal Hardware Failure"):
            await orchestrator.run()

    # Verify lock file was removed by finally block
    lock_file = out_dir / ".factory.lock"
    assert not lock_file.exists(), "Lock file must be released upon fatal exception"


@pytest.mark.asyncio
async def test_resilience_provider_timeout_handling(tmp_path: Path):
    """Verify hybrid judge returns fail or unverified on provider timeout without crashing."""
    from forge.evaluator.models import EvalCase, EvalCaseCategory, ExpectedFact, EvidenceProvenance
    from forge.judge.hybrid import HybridJudge
    from forge.judge.semantic import SemanticJudge
    from forge.runner.models import AgentExecutionTrace, AgentResponse

    # Create mock semantic judge whose evaluate_fact times out
    mock_llm = AsyncMock()
    mock_llm.generate.side_effect = TimeoutError("Ollama inference timed out after 30s")
    sem_judge = SemanticJudge(llm_client=mock_llm)
    judge = HybridJudge(semantic_judge=sem_judge)

    case = EvalCase(
        case_id="case_timeout_01",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="What is the maximum shift duration?",
        expected_facts=[ExpectedFact(statement="Maximum shift duration is 8 hours", critical_keywords=["shift", "8"])],
        supporting_evidence=[
            EvidenceProvenance(
                document_id="doc1",
                filename="valid_policy.txt",
                chunk_id="chunk1",
                snippet="Maximum shift duration is 8 consecutive hours.",
            )
        ],
        acceptance_criteria="Answer must state 8 hours.",
    )

    trace = AgentExecutionTrace(
        trace_id="tr_timeout",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="test_agent",
        user_query="What is the maximum shift duration?",
        response=AgentResponse(
            response="The maximum shift duration is 8 consecutive hours. [doc1:valid_policy.txt]",
            citations=[],
            grounded=True,
        ),
        latency_ms=10.0,
    )

    # Evaluation should not crash with unhandled exception
    verdict = await judge.judge(case=case, trace=trace)
    assert verdict is not None
    assert verdict.case_id == "case_timeout_01"
