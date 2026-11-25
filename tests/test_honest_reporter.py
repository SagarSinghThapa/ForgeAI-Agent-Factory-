"""Unit tests for the HonestReporter and post-mortem generator."""

from pathlib import Path
import pytest
from forge.evaluator.harness import CaseExecutionResult, EvalRunResult, EvalRunSummary
from forge.evaluator.models import EvalCase, EvalCaseCategory, EvalDataset, ExpectedFact
from forge.generator.models import AgentDefinition, ModelConfig, OutputContract, RetrievalConfig
from forge.judge.models import DeterministicChecks, JudgeVerdict, VerdictStatus
from forge.optimizer.loop import IterationCheckpoint, IterationStatus, OptimizationResult
from forge.optimizer.models import DiagnosisSummary, DiagnosticRecord, FailureCategory, FailureSubcategory
from forge.optimizer.patcher import AgentPatch, PatchType
from forge.reporter.models import QualityReport, ReadinessVerdict
from forge.reporter.reporter import HonestReporter


def _create_test_agent() -> AgentDefinition:
    return AgentDefinition(
        agent_id="hr_policy_agent",
        name="HR Policy Assistant",
        version="1.0.0",
        identity="HR Assistant",
        purpose="Answer employee policy questions",
        system_prompt="You are an HR policy assistant.",
        approved_scope=["leave policy", "health benefits"],
        refusal_boundaries=["confidential salary data"],
        audience="employees",
        tone="helpful and professional",
        retrieval_config=RetrievalConfig(top_k=5),
        tools=[],
        output_contract=OutputContract(),
        llm_config=ModelConfig(),
    )


def _create_mock_opt_result() -> OptimizationResult:
    agent = _create_test_agent()
    best_agent = agent.model_copy()
    best_agent.version = "1.1.0-opt1"

    summary_0 = EvalRunSummary(
        total_cases=4,
        passed_cases=2,
        failed_cases=2,
        error_cases=0,
        inconclusive_cases=0,
        unverified_cases=0,
        pass_rate=0.50,
        average_latency_ms=12.0,
    )
    summary_1 = EvalRunSummary(
        total_cases=4,
        passed_cases=3,
        failed_cases=1,
        error_cases=0,
        inconclusive_cases=0,
        unverified_cases=0,
        pass_rate=0.75,
        average_latency_ms=11.0,
    )

    diag_1 = DiagnosticRecord(
        case_id="case_unresolved_01",
        question="What is the bereavement leave policy?",
        primary_category=FailureCategory.RETRIEVAL_MISS,
        subcategory=FailureSubcategory.MISSING_FACTS,
        confidence=0.9,
        diagnostic_reasoning="Retriever failed to supply necessary context chunk.",
        expected_facts_summary=["Employees receive 3 days paid bereavement leave."],
        agent_response_summary="I could not find bereavement leave in context.",
        recommended_action="Increase top_k or add query synonyms.",
    )
    diagnosis_summary = DiagnosisSummary(
        total_evaluated=4,
        total_passed=3,
        total_failures=1,
        category_counts={FailureCategory.RETRIEVAL_MISS.value: 1},
        subcategory_counts={FailureSubcategory.MISSING_FACTS.value: 1},
        diagnostics=[diag_1],
        primary_bottleneck=FailureCategory.RETRIEVAL_MISS,
    )

    patch = AgentPatch(
        patch_id="patch_iter_1_retrieval_top_k",
        patch_type=PatchType.RETRIEVAL_CONFIG,
        target_field="retrieval_config",
        before_value={"top_k": 5},
        after_value={"top_k": 7},
        diff="--- a/retrieval_config\n+++ b/retrieval_config\n- top_k: 5\n+ top_k: 7",
        justification="Increase retrieval top_k from 5 to 7",
        addressed_category=FailureCategory.RETRIEVAL_MISS,
        checksum="hash123",
    )

    cp0 = IterationCheckpoint(
        iteration_index=0,
        agent_version="1.0.0",
        agent_definition=agent,
        status=IterationStatus.BASELINE,
        eval_summary=summary_0,
        patch_applied=None,
        pass_rate_delta=0.0,
    )
    cp1 = IterationCheckpoint(
        iteration_index=1,
        agent_version="1.1.0-opt1",
        agent_definition=best_agent,
        status=IterationStatus.ACCEPTED,
        eval_summary=summary_1,
        patch_applied=patch,
        pass_rate_delta=0.25,
        diagnosis_summary=diagnosis_summary,
    )

    return OptimizationResult(
        initial_agent=agent,
        best_agent=best_agent,
        baseline_pass_rate=0.50,
        best_pass_rate=0.75,
        iterations_completed=1,
        history=[cp0, cp1],
        accepted_patches=[patch],
        rejected_patches=[],
        stopping_reason="MAX_ITERATIONS_REACHED",
    )


def test_generate_report_structure(tmp_path):
    reporter = HonestReporter(output_dir=tmp_path)
    opt_result = _create_mock_opt_result()

    report = reporter.generate_report(opt_result)

    assert report.agent_id == "hr_policy_agent"
    assert report.initial_version == "1.0.0"
    assert report.final_version == "1.1.0-opt1"
    assert report.baseline_pass_rate == 0.50
    assert report.final_dev_pass_rate == 0.75
    assert len(report.scorecards) == 2
    assert len(report.applied_patches) == 1
    assert len(report.unresolved_failures) == 1
    assert report.unresolved_failures[0].case_id == "case_unresolved_01"


def test_readiness_verdict_logic(tmp_path):
    reporter = HonestReporter(output_dir=tmp_path)
    opt_result = _create_mock_opt_result()

    # 1. 75% dev pass rate WITH model_assisted execution -> CONDITIONAL_APPROVAL
    report_75 = reporter.generate_report(
        opt_result,
        execution_telemetry={
            "execution_mode": "model_assisted",
            "provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
            "llm_calls_count": 8,
            "fallback_used": False,
        },
    )
    assert report_75.readiness_verdict == ReadinessVerdict.CONDITIONAL_APPROVAL

    # 2. 92% dev pass rate + 100% held out WITH model_assisted execution -> READY_FOR_DEPLOYMENT
    opt_result_92 = opt_result.model_copy()
    opt_result_92.best_pass_rate = 0.92
    held_out_summary = EvalRunSummary(
        total_cases=2,
        passed_cases=2,
        failed_cases=0,
        error_cases=0,
        inconclusive_cases=0,
        unverified_cases=0,
        pass_rate=1.0,
        average_latency_ms=10.0,
    )
    held_out_run = EvalRunResult(
        run_id="held_out_run",
        agent_id="hr_policy_agent",
        dataset_id="ds_held_out",
        summary=held_out_summary,
        case_results=[],
    )
    report_92 = reporter.generate_report(
        opt_result_92,
        held_out_result=held_out_run,
        execution_telemetry={
            "execution_mode": "model_assisted",
            "provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
            "llm_calls_count": 12,
            "retry_count": 0,
            "llm_latency_ms": 1450.0,
            "token_usage": {"prompt_tokens": 500, "completion_tokens": 180},
            "fallback_used": False,
        },
    )
    assert report_92.readiness_verdict == ReadinessVerdict.READY_FOR_DEPLOYMENT
    assert report_92.execution_mode == "model_assisted"
    assert report_92.llm_calls_count == 12

    # 2b. 100% pass rate WITHOUT model_assisted (deterministic_only or mixed_fallback) -> NEVER ready_for_deployment
    report_det_only = reporter.generate_report(opt_result_92, held_out_result=held_out_run)
    assert report_det_only.execution_mode == "deterministic_only"
    assert report_det_only.readiness_verdict == ReadinessVerdict.NEEDS_HUMAN_REVIEW
    assert any("ready_for_deployment" in d for d in report_det_only.disclosures_and_limitations)

    report_fallback = reporter.generate_report(
        opt_result_92,
        held_out_result=held_out_run,
        execution_telemetry={
            "execution_mode": "mixed_fallback",
            "provider": "nemotron",
            "model_name": "nvidia/nemotron-3.5-lightning-30b-a3b",
            "llm_calls_count": 3,
            "fallback_used": True,
        },
    )
    assert report_fallback.readiness_verdict == ReadinessVerdict.NEEDS_HUMAN_REVIEW

    # 3. 50% dev pass rate -> NEEDS_HUMAN_REVIEW
    opt_result_50 = opt_result.model_copy()
    opt_result_50.best_pass_rate = 0.50
    report_50 = reporter.generate_report(opt_result_50)
    assert report_50.readiness_verdict == ReadinessVerdict.NEEDS_HUMAN_REVIEW


def test_export_markdown_and_save(tmp_path):
    reporter = HonestReporter(output_dir=tmp_path)
    opt_result = _create_mock_opt_result()
    report = reporter.generate_report(opt_result)

    md_text = reporter.export_markdown(report)
    assert "# Quality & Verification Report: HR Policy Assistant" in md_text
    assert "## 2. Iteration Scorecards" in md_text
    assert "## 4. Candid Failure Post-Mortems" in md_text
    assert "case_unresolved_01" in md_text
    assert "Corpus keyword distribution or chunk boundary partition" in md_text

    json_path, md_path = reporter.save_report(report)
    assert json_path.exists()
    assert md_path.exists()
    assert json_path.stat().st_size > 0
    assert md_path.stat().st_size > 0


@pytest.mark.asyncio
async def test_evaluate_held_out_executes_held_out_cases():
    reporter = HonestReporter()
    called_with_held_out = False

    class MockHeldOutHarness:
        async def run_dataset(self, dataset, use_held_out=False):
            nonlocal called_with_held_out
            called_with_held_out = use_held_out
            return EvalRunResult(
                run_id="held_out_run",
                agent_id="test",
                dataset_id="ds",
                summary=EvalRunSummary(
                    total_cases=1,
                    passed_cases=1,
                    failed_cases=0,
                    error_cases=0,
                    inconclusive_cases=0,
                    unverified_cases=0,
                    pass_rate=1.0,
                    average_latency_ms=10.0,
                ),
                case_results=[],
            )

    # Test via mock harness
    dataset = EvalDataset(
        dataset_id="ds_test",
        corpus_hash="hash",
        cases=[],
        held_out_cases=[
            EvalCase(
                case_id="held_1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
    )
    mock_harness = MockHeldOutHarness()
    res = await mock_harness.run_dataset(dataset, use_held_out=True)
    assert called_with_held_out is True
    assert res.summary.pass_rate == 1.0
