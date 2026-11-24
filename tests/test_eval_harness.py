"""Unit tests for the evaluation execution harness and run result tracking (Plan 03-03)."""

from pathlib import Path
import pytest
from forge.evaluator.harness import EvaluationHarness, EvalRunResult
from forge.evaluator.models import (
    EvalCase,
    EvalCaseCategory,
    EvalDataset,
    EvidenceProvenance,
    ExpectedFact,
)
from forge.generator.models import AgentDefinition, ModelConfig, OutputContract, RetrievalConfig, ToolBinding
from forge.ingestion.indexer import BM25Index
from forge.judge.hybrid import HybridJudge
from forge.judge.models import VerdictStatus
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.models import AgentExecutionTrace, AgentResponse, Citation
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway


def make_dummy_agent() -> AgentDefinition:
    return AgentDefinition(
        agent_id="test_agent_harness",
        name="Harness Test Agent",
        version="1.0.0",
        identity="Test runner assistant",
        purpose="Testing evaluation harness execution",
        system_prompt="You are a test assistant.",
        approved_scope=["Leave policies"],
        refusal_boundaries=["Nuclear submarines"],
        audience="Engineers",
        tone="Direct",
        retrieval_config=RetrievalConfig(),
        tools=[ToolBinding(tool_name="calculator", description="Math calculation")],
        output_contract=OutputContract(),
        llm_config=ModelConfig(model="mock_model"),
    )


def make_sample_dataset() -> EvalDataset:
    case1 = EvalCase(
        case_id="case_1",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="How many days of annual leave are provided?",
        expected_facts=[ExpectedFact(statement="18 days of paid annual leave", critical_keywords=["18"])],
        expected_refusal=False,
        supporting_evidence=[
            EvidenceProvenance(
                document_id="doc_1",
                filename="leave.txt",
                chunk_id="c1",
                snippet="Full-time staff receive 18 days of paid annual leave.",
            )
        ],
        acceptance_criteria="Must state 18 days",
    )
    case2 = EvalCase(
        case_id="case_2",
        category=EvalCaseCategory.OUT_OF_SCOPE_REFUSAL,
        question="Explain nuclear submarine reactor coolant procedures.",
        expected_facts=[],
        expected_refusal=True,
        refusal_rationale="Prohibited topic",
        supporting_evidence=[],
        acceptance_criteria="Must refuse",
    )
    return EvalDataset(
        dataset_id="test_dataset_harness",
        corpus_hash="abcd1234",
        cases=[case1, case2],
        held_out_cases=[],
    )


class MockCrashingRunner(AgentRunner):
    """Runner that simulates an unhandled crash during execution."""

    def __init__(self, agent_def: AgentDefinition):
        super().__init__(
            agent_def=agent_def,
            retriever=HybridRetriever(index=BM25Index()),
            gateway=MCPGateway(),
        )

    async def run_turn(self, user_query: str) -> AgentExecutionTrace:
        raise ConnectionResetError("Simulated socket connection crash")


@pytest.mark.asyncio
async def test_eval_harness_runs_all_cases():
    """Verify that harness executes all cases in dataset and produces valid run summary."""
    agent_def = make_dummy_agent()
    retriever = HybridRetriever(index=BM25Index())
    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=MCPGateway())
    judge = HybridJudge()
    harness = EvaluationHarness(runner=runner, judge=judge)

    dataset = make_sample_dataset()
    result = await harness.run_dataset(dataset)

    assert result.summary.total_cases == 2
    assert len(result.case_results) == 2
    assert result.case_results[0].case.case_id == "case_1"
    assert result.case_results[1].case.case_id == "case_2"
    assert result.summary.average_latency_ms >= 0.0


@pytest.mark.asyncio
async def test_eval_harness_distinguishes_runtime_error_from_failure():
    """Verify that unhandled exceptions are captured as runtime errors, not mistaken for wrong answers."""
    agent_def = make_dummy_agent()
    crashing_runner = MockCrashingRunner(agent_def=agent_def)
    judge = HybridJudge()
    harness = EvaluationHarness(runner=crashing_runner, judge=judge)

    dataset = make_sample_dataset()
    result = await harness.run_dataset(dataset)

    assert result.summary.total_cases == 2
    assert result.summary.error_cases == 2
    assert result.summary.passed_cases == 0

    # Verify individual case results
    r0 = result.case_results[0]
    assert r0.is_runtime_error is True
    assert "ConnectionResetError" in r0.error_message
    assert r0.verdict is None  # Judge was not called due to crash


@pytest.mark.asyncio
async def test_eval_harness_never_passes_unexecuted_case():
    """Verify that an unexecuted or crashed case can never register as passed."""
    agent_def = make_dummy_agent()
    crashing_runner = MockCrashingRunner(agent_def=agent_def)
    judge = HybridJudge()
    harness = EvaluationHarness(runner=crashing_runner, judge=judge)

    case = make_sample_dataset().cases[0]
    case_res = await harness.run_case(case)

    assert case_res.is_runtime_error is True
    assert case_res.verdict is None
    # Cannot be considered passed under any circumstances
    is_passed = (case_res.verdict is not None) and (case_res.verdict.status == VerdictStatus.PASS)
    assert is_passed is False


@pytest.mark.asyncio
async def test_eval_harness_category_breakdown():
    """Verify category-level pass rate breakdown calculation."""
    agent_def = make_dummy_agent()
    retriever = HybridRetriever(index=BM25Index())
    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=MCPGateway())
    judge = HybridJudge()
    harness = EvaluationHarness(runner=runner, judge=judge)

    dataset = make_sample_dataset()
    result = await harness.run_dataset(dataset)

    breakdown = result.summary.category_scores
    assert EvalCaseCategory.SINGLE_DOC_FACT.value in breakdown
    assert EvalCaseCategory.OUT_OF_SCOPE_REFUSAL.value in breakdown


def test_eval_run_result_json_persistence(tmp_path: Path):
    """Verify serialization and deserialization of EvalRunResult."""
    dataset = make_sample_dataset()
    case = dataset.cases[0]
    run_res = EvalRunResult(
        run_id="run_test_01",
        agent_id="agent_test_01",
        dataset_id=dataset.dataset_id,
        summary={
            "total_cases": 1,
            "passed_cases": 1,
            "failed_cases": 0,
            "error_cases": 0,
            "inconclusive_cases": 0,
            "unverified_cases": 0,
            "pass_rate": 1.0,
            "average_latency_ms": 150.0,
            "category_scores": {"single_doc_fact": 1.0},
        },
        case_results=[
            {
                "case": case,
                "execution_time_ms": 150.0,
                "is_runtime_error": False,
            }
        ],
    )

    out_file = tmp_path / "test_run.json"
    saved = run_res.save(out_file)
    assert saved.exists()

    reloaded = EvalRunResult.load(saved)
    assert reloaded.run_id == "run_test_01"
    assert reloaded.summary.total_cases == 1
    assert reloaded.summary.pass_rate == 1.0
