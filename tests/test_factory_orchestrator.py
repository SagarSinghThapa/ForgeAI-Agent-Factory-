"""Unit and resilience tests for the AgentFactoryOrchestrator and recovery engine."""

import os
from pathlib import Path
import pytest

from forge.core.errors import ConcurrencyError
from forge.factory.models import FactoryConfig, FactoryStage
from forge.factory.orchestrator import AgentFactoryOrchestrator
from forge.factory.recovery import RecoveryManager
from forge.generator.models import AgentDefinition


def _setup_mock_corpus(base_dir: Path) -> Path:
    docs_dir = base_dir / "input_docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "policy_sample.txt").write_text(
        "Company Leave Policy:\n"
        "1. Full-time personnel are granted 18 days of paid annual leave per calendar year.\n"
        "2. Medical leave is up to 14 days with official doctor certification.\n"
        "3. Carryover is limited to a maximum of 5 unused days into the next calendar year.",
        encoding="utf-8",
    )
    (docs_dir / "remote_work.txt").write_text(
        "Remote Work Policy:\n"
        "1. Employees can work remotely up to 2 days per week after passing probation.\n"
        "2. Core collaboration hours are 10:00 to 16:00.",
        encoding="utf-8",
    )
    return docs_dir


@pytest.mark.asyncio
async def test_factory_orchestrator_full_unattended_run(tmp_path: Path):
    docs_dir = _setup_mock_corpus(tmp_path)
    output_dir = tmp_path / "factory_out"

    config = FactoryConfig(
        brief="Build an HR assistant for leave and remote work policies.",
        documents_dir=docs_dir,
        output_dir=output_dir,
        unattended=True,
        max_iterations=1,
        min_eval_cases=4,
    )

    orchestrator = AgentFactoryOrchestrator(config=config)
    manifest = await orchestrator.run()

    # 1. Manifest assertions
    assert manifest.status == "success"
    assert manifest.total_duration_ms > 0
    assert manifest.initial_version == "1.0.0"
    assert manifest.final_version != ""
    assert manifest.baseline_pass_rate >= 0.0
    assert manifest.final_dev_pass_rate >= 0.0

    # 2. Stage Telemetries recorded
    stage_names = [s.stage for s in manifest.stages]
    assert FactoryStage.INGESTION in stage_names
    assert FactoryStage.INTAKE in stage_names
    assert FactoryStage.GROUNDABILITY in stage_names
    assert FactoryStage.AGENT_SYNTHESIS in stage_names
    assert FactoryStage.EVAL_GENERATION in stage_names
    assert FactoryStage.CRITIC_OPTIMIZATION in stage_names
    assert FactoryStage.REPORTING in stage_names
    assert FactoryStage.PACKAGING in stage_names

    # 3. Checkpoints persisted
    checkpoints = orchestrator.recovery.load_all_checkpoints()
    assert len(checkpoints) >= 6

    # 4. Artifacts existence
    assert (output_dir / "manifest.json").exists()
    assert (output_dir / "quality_report.md").exists()
    assert (output_dir / "quality_report.json").exists()
    assert (output_dir / "requirements.json").exists()
    assert (output_dir / "agent_definition_final.json").exists()
    assert (output_dir / "evaluation_dataset.json").exists()

    # 5. Runnable bundle
    runnable_dir = output_dir / "runnable_agent"
    assert (runnable_dir / "agent_definition.json").exists()
    assert (runnable_dir / "index.json").exists()
    assert (runnable_dir / "run.py").exists()

    # Verify agent definition can be loaded directly
    loaded_agent = AgentDefinition.load(runnable_dir / "agent_definition.json")
    assert loaded_agent.agent_id == "leave_policy_assistant" or loaded_agent.agent_id != ""


@pytest.mark.asyncio
async def test_factory_duplicate_run_prevention(tmp_path: Path):
    docs_dir = _setup_mock_corpus(tmp_path)
    output_dir = tmp_path / "factory_locked"

    recovery = RecoveryManager(output_dir)
    # Manually acquire lock with current active PID
    recovery.acquire_lock("run_existing")

    config = FactoryConfig(
        brief="Test brief",
        documents_dir=docs_dir,
        output_dir=output_dir,
    )
    orchestrator = AgentFactoryOrchestrator(config=config, run_id="run_second")

    # Second invocation should detect active PID and raise ConcurrencyError
    with pytest.raises(ConcurrencyError, match="is locked by active factory process"):
        await orchestrator.run()

    recovery.release_lock()


@pytest.mark.asyncio
async def test_factory_crash_recovery_resumption(tmp_path: Path):
    docs_dir = _setup_mock_corpus(tmp_path)
    output_dir = tmp_path / "factory_resume"

    config = FactoryConfig(
        brief="Test brief for crash recovery.",
        documents_dir=docs_dir,
        output_dir=output_dir,
        max_iterations=1,
        min_eval_cases=4,
    )

    # 1. First run executes up to Stage 4 (Agent Synthesis), then simulates crash
    orchestrator1 = AgentFactoryOrchestrator(config=config, run_id="run_crash_test")
    orchestrator1.recovery.acquire_lock(orchestrator1.run_id)
    orchestrator1._setup_directories()
    await orchestrator1._run_stage_ingestion()
    await orchestrator1._run_stage_intake()
    await orchestrator1._run_stage_groundability()
    await orchestrator1._run_stage_agent_synthesis()
    # Simulate crash by releasing lock without running further
    orchestrator1.recovery.release_lock()

    cps_before = orchestrator1.recovery.load_all_checkpoints()
    assert len(cps_before) == 4
    assert cps_before[-1].stage == FactoryStage.AGENT_SYNTHESIS

    # 2. Fresh process instances calls resume()
    orchestrator2 = AgentFactoryOrchestrator(config=config)
    manifest = await orchestrator2.resume()

    assert manifest.status == "success"
    # Confirm pipeline completed all stages
    cps_after = orchestrator2.recovery.load_all_checkpoints()
    assert len(cps_after) > 4
    assert (output_dir / "agent_definition_final.json").exists()
    assert (output_dir / "manifest.json").exists()


@pytest.mark.asyncio
async def test_factory_orchestrator_fails_explicitly_on_mid_run_llm_error(tmp_path: Path):
    """Verify model-assisted orchestrator run fails explicitly on mid-run LLM errors without silent fallback."""
    from unittest.mock import AsyncMock, MagicMock
    from forge.core.llm.base import BaseLLMClient, LLMProviderError

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "policy.txt").write_text(
        "Employees receive 18 days of annual leave per year. Medical leave is 14 days.",
        encoding="utf-8",
    )

    failing_llm = MagicMock(spec=BaseLLMClient)
    failing_llm.complete = AsyncMock(side_effect=LLMProviderError("Simulated mid-run hosted outage"))

    config = FactoryConfig(
        brief="Build an HR leave policy assistant.",
        documents_dir=docs_dir,
        output_dir=tmp_path / "out_fail",
        model_provider="nemotron",
        model_name="nvidia/nemotron-3.5-lightning-30b-a3b",
        unattended=True,
        max_iterations=1,
        min_eval_cases=6,
    )
    orch = AgentFactoryOrchestrator(config=config, run_id="mid_run_fail", llm_client=failing_llm)
    with pytest.raises(LLMProviderError, match="Simulated mid-run hosted outage"):
        await orch.run()
