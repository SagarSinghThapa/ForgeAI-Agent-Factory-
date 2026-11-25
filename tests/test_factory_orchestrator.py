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


@pytest.mark.asyncio
async def test_stage_telemetry_deltas_and_resume_no_double_counting(tmp_path: Path):
    """Verify per-stage LLM telemetry deltas and resume aggregation never double-count."""
    import json
    from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus

    class TelemetryStubLLMClient(BaseLLMClient):
        def __init__(self):
            self.model = "stub-nemotron"
            self._init_telemetry("nemotron", self.model)

        async def complete(self, prompt: str, system_prompt: str = None, temperature: float = 0.0, max_tokens: int = 2048) -> str:
            self._record_telemetry(latency_ms=25.0, retries=0, prompt_tokens=10, completion_tokens=5, reasoning_tokens=0)
            if "clarification questions" in prompt:
                return json.dumps([{
                    "question_id": "q1",
                    "question": "Which employees are covered?",
                    "rationale": "Scope clarity.",
                    "default_answer": "All full-time employees.",
                    "category": "scope",
                }])
            if "StructuredRequirements" in prompt:
                return json.dumps({
                    "project_name": "HR Leave Assistant",
                    "scope": "Leave policy",
                    "target_audience": "Staff",
                    "tone": "Clear",
                    "must_answer_topics": ["Annual leave entitlement"],
                    "must_refuse_topics": ["Executive compensation"],
                    "assumptions": ["Cite official policy"],
                })
            if "claimed_capability" in prompt:
                return json.dumps({
                    "status": "SUPPORTED",
                    "confidence": 0.9,
                    "reasoning": "Supported by leave policy.",
                    "matching_chunk_ids": [],
                    "missing_evidence": None,
                })
            return json.dumps({
                "response": "Full-time employees receive 18 days of annual leave.",
                "citations": [],
                "refusal": False,
                "verdict": "PASS",
                "overall_score": 0.9,
                "fact_accuracy_score": 0.9,
                "grounding_score": 0.9,
                "refusal_compliance_score": 1.0,
                "tool_validity_score": 1.0,
                "reasoning": "Accurate.",
            })

        async def check_health(self) -> ProviderHealthReport:
            return ProviderHealthReport(provider_name="nemotron", configured_model=self.model, endpoint="stub", status=ProviderStatus.ONLINE)

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "policy.txt").write_text(
        "Full-time employees receive 18 days of paid annual leave per year. Sick leave is 14 days.",
        encoding="utf-8",
    )

    out_dir = tmp_path / "resume_tel_run"
    cfg = FactoryConfig(
        brief="Build an HR Leave Assistant for employees.",
        documents_dir=docs_dir,
        output_dir=out_dir,
        model_provider="nemotron",
        model_name="stub-nemotron",
        unattended=True,
        max_iterations=1,
        min_eval_cases=6,
    )

    # 1. Run Stages 1-2 with client1 (Intake uses 2 LLM calls)
    client1 = TelemetryStubLLMClient()
    orch1 = AgentFactoryOrchestrator(config=cfg, run_id="resume_tel_run", llm_client=client1)
    orch1.recovery.acquire_lock(orch1.run_id)
    orch1._setup_directories()
    await orch1._run_stage_ingestion()
    await orch1._run_stage_intake()
    orch1.recovery.release_lock()
    intake_tel = next(t for t in orch1.stage_telemetries if t.stage == FactoryStage.INTAKE)
    assert intake_tel.metrics["llm_calls"] == 2

    # 2. Resume remaining stages with fresh client2 (client2 starts at 0)
    client2 = TelemetryStubLLMClient()
    orch2 = AgentFactoryOrchestrator(config=cfg, run_id="resume_tel_run", llm_client=client2)
    manifest = await orch2.resume()
    assert manifest.execution_mode == "model_assisted"
    assert manifest.provider == "nemotron"
    assert manifest.llm_calls_count == 2 + client2.get_telemetry().call_count
    assert manifest.token_usage["prompt_tokens"] == manifest.llm_calls_count * 10


@pytest.mark.live_llm
@pytest.mark.asyncio
async def test_live_nemotron_factory_stages_smoke(tmp_path: Path):
    """Small live Nemotron smoke test verifying Intake, Groundability, Runner, and SemanticJudge telemetry."""
    from forge.core.config import settings
    from forge.core.llm.factory import resolve_llm_client
    from forge.intake.interviewer import IntakeInterviewer
    from forge.guard.checker import GroundabilityGuard
    from forge.generator.models import AgentDefinition, ModelConfig, OutputContract, RetrievalConfig
    from forge.ingestion.pipeline import DocumentIngestionPipeline
    from forge.ingestion.indexer import BM25Index
    from forge.retrieval.hybrid import HybridRetriever
    from forge.runner.runner import AgentRunner
    from forge.judge.semantic import SemanticJudge
    from forge.evaluator.models import EvalCase, EvalCaseCategory, ExpectedFact

    if not settings.nvidia_api_key or not settings.nvidia_api_key.strip():
        pytest.skip("NVIDIA_API_KEY not configured")

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "internship_rules.txt").write_text(
        "Students may apply for internships beginning in their third academic year. "
        "Internships lasting more than 12 weeks require departmental approval.",
        encoding="utf-8",
    )
    pipeline = DocumentIngestionPipeline(base_dir=docs_dir)
    ingestion = pipeline.ingest_directory(docs_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    client = resolve_llm_client(provider="nemotron", model_name="nvidia/nemotron-3.5-lightning-30b-a3b", strict=True)
    assert client is not None

    # 1. Intake async call
    interviewer = IntakeInterviewer(llm_client=client, max_questions=2)
    answers = await interviewer.conduct_interview_async(
        brief="Build a College Internship Policy Assistant.",
        documents_summary="internship_rules.txt",
        interactive=False,
    )
    assert len(answers) >= 1

    # 2. Groundability async call
    guard = GroundabilityGuard(index=index, llm_client=client)
    assessment = await guard.assess_capability_async("Third academic year internship eligibility and 12 week departmental approval")
    assert assessment.status.value in ("SUPPORTED", "PARTIALLY_SUPPORTED")

    # 3. AgentRunner live turn
    agent_def = AgentDefinition(
        agent_id="smoke_intern_agent",
        name="Internship Assistant",
        version="1.0.0",
        identity="Policy assistant",
        purpose="Answer internship rules",
        system_prompt="Answer concisely from document evidence with JSON citations.",
        approved_scope=["internship rules"],
        refusal_boundaries=["salary guarantees"],
        audience="students",
        tone="clear",
        retrieval_config=RetrievalConfig(top_k=3),
        tools=[],
        output_contract=OutputContract(),
        llm_config=ModelConfig(provider="nemotron", model="nvidia/nemotron-3.5-lightning-30b-a3b"),
    )
    runner = AgentRunner(
        agent_def=agent_def,
        retriever=HybridRetriever(index=index),
        llm_client=client,
        raise_on_llm_error=True,
    )
    trace = await runner.run_turn("When can students apply for internships?")
    assert len(trace.response.response.strip()) > 0

    # 4. SemanticJudge live verdict
    judge = SemanticJudge(llm_client=client)
    case = EvalCase(
        case_id="smoke_case_1",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="When can students apply for internships?",
        expected_facts=[
            ExpectedFact(
                statement="Students may apply for internships beginning in their third academic year.",
                critical_keywords=["third academic year"],
            )
        ],
        acceptance_criteria="Mention third academic year.",
    )
    sem_checks = await judge.evaluate(case, trace)
    assert sem_checks.factual_consistency_score >= 0.0
    assert sem_checks.claim_support_score >= 0.0

    # 5. Telemetry confirms >= 4 genuine live calls
    snap = client.get_telemetry()
    assert snap.provider == "nemotron"
    assert snap.call_count >= 4
    assert snap.total_latency_ms > 0
    print(
        f"LIVE_SMOKE_TELEMETRY: calls={snap.call_count}, latency_ms={snap.total_latency_ms}, "
        f"prompt_tokens={snap.prompt_tokens}, completion_tokens={snap.completion_tokens}, reasoning_tokens={snap.reasoning_tokens}"
    )
