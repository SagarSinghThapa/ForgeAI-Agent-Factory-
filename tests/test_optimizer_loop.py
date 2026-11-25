"""Unit tests for SurgicalPatcher and the autonomous OptimizationLoop controller."""

import json
from pathlib import Path
import pytest
from forge.evaluator.harness import CaseExecutionResult, EvalRunResult, EvalRunSummary, EvaluationHarness
from forge.evaluator.models import EvalCase, EvalCaseCategory, EvalDataset, ExpectedFact
from forge.generator.models import AgentDefinition, ModelConfig, OutputContract, RetrievalConfig
from forge.judge.models import DeterministicChecks, JudgeVerdict, SemanticChecks, VerdictStatus
from forge.optimizer.loop import IterationCheckpoint, IterationStatus, OptimizationLoop, OptimizationResult
from forge.optimizer.models import DiagnosisSummary, DiagnosticRecord, FailureCategory, FailureSubcategory
from forge.optimizer.patcher import AgentPatch, PatchType, SurgicalPatcher
from forge.runner.models import AgentExecutionTrace, AgentResponse


def _create_test_agent(
    agent_id: str = "test_agent",
    top_k: int = 5,
    prompt: str = "You are a helpful assistant.",
    boundaries: list = None,
) -> AgentDefinition:
    return AgentDefinition(
        agent_id=agent_id,
        name="Test Agent",
        version="1.0.0",
        identity="Helpful test agent",
        purpose="Testing optimizer",
        system_prompt=prompt,
        approved_scope=["general policy"],
        refusal_boundaries=boundaries or ["confidential executive compensation"],
        audience="employees",
        tone="professional",
        retrieval_config=RetrievalConfig(top_k=top_k, query_expansion_enabled=False),
        tools=[],
        output_contract=OutputContract(),
        llm_config=ModelConfig(),
    )


def _create_mock_diagnosis(
    category: FailureCategory,
    subcategory: FailureSubcategory = FailureSubcategory.NONE,
    question: str = "Test question?",
) -> DiagnosisSummary:
    diag = DiagnosticRecord(
        case_id="case_01",
        question=question,
        primary_category=category,
        subcategory=subcategory,
        confidence=0.9,
        diagnostic_reasoning="Test reasoning",
        expected_facts_summary=["Employees receive 20 days annual leave."],
        retrieved_evidence_summary=["No matching chunks."],
        agent_response_summary="Agent response",
        recommended_action="Take action",
    )
    counts = {c.value: 0 for c in FailureCategory}
    counts[category.value] = 1
    sub_counts = {s.value: 0 for s in FailureSubcategory}
    sub_counts[subcategory.value] = 1

    return DiagnosisSummary(
        total_evaluated=1,
        total_passed=0,
        total_failures=1,
        category_counts=counts,
        subcategory_counts=sub_counts,
        diagnostics=[diag],
        primary_bottleneck=category,
    )


class MockHarness:
    """Mock evaluation harness returning predefined EvalRunResults for testing loop dynamics."""

    def __init__(self, pass_rate_sequence: list, on_dataset_called=None):
        self.pass_rate_sequence = pass_rate_sequence
        self.call_count = 0
        self.on_dataset_called = on_dataset_called

    async def run_dataset(self, dataset: EvalDataset, use_held_out: bool = False) -> EvalRunResult:
        if self.on_dataset_called:
            self.on_dataset_called(dataset, use_held_out)

        idx = min(self.call_count, len(self.pass_rate_sequence) - 1)
        pass_rate, fail_cat, sub_cat = self.pass_rate_sequence[idx]
        self.call_count += 1

        total = 4
        passed = int(total * pass_rate)
        failed = total - passed

        summary = EvalRunSummary(
            total_cases=total,
            passed_cases=passed,
            failed_cases=failed,
            error_cases=0,
            inconclusive_cases=0,
            unverified_cases=0,
            pass_rate=pass_rate,
            average_latency_ms=10.0,
        )

        case_results = []
        for i in range(total):
            is_pass = i < passed
            status = VerdictStatus.PASS if is_pass else VerdictStatus.FAIL
            case = EvalCase(
                case_id=f"c_{i}",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="What is the policy?",
                expected_facts=[ExpectedFact(statement="Policy details.")],
                expected_refusal=(sub_cat == FailureSubcategory.FALSE_ACCEPTANCE and not is_pass),
                acceptance_criteria="State details.",
            )
            resp = AgentResponse(
                response="Response" if is_pass else "Incomplete",
                citations=[],
                refusal=(sub_cat == FailureSubcategory.FALSE_REFUSAL and not is_pass),
                tools_called=[],
            )
            trace = AgentExecutionTrace(
                trace_id=f"t_{i}",
                timestamp="2026-11-24T10:00:00Z",
                agent_id="test_agent",
                user_query="What is the policy?",
                retrieved_chunk_ids=[],
                retrieved_chunks=[],
                response=resp,
                latency_ms=5.0,
            )
            verdict = JudgeVerdict(
                case_id=f"c_{i}",
                status=status,
                confidence=0.9,
                overall_score=1.0 if is_pass else 0.2,
                deterministic_checks=DeterministicChecks(
                    contract_compliance=True,
                    citation_validity=not (fail_cat == FailureCategory.HALLUCINATION and not is_pass),
                    citation_provenance=True,
                    refusal_correctness=not (fail_cat == FailureCategory.WRONG_REFUSAL and not is_pass),
                    tool_selection_validity=True,
                    fact_containment_score=1.0 if is_pass else 0.0,
                    passed=is_pass,
                    failures=[],
                ),
                explanation="Mock verdict",
            )
            case_results.append(
                CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=5.0)
            )

        return EvalRunResult(
            run_id=f"mock_run_{self.call_count}",
            agent_id="test_agent",
            dataset_id=dataset.dataset_id,
            summary=summary,
            case_results=case_results,
        )


def test_surgical_patcher_retrieval_miss():
    patcher = SurgicalPatcher(max_top_k=10)
    agent = _create_test_agent(top_k=5)
    diag = _create_mock_diagnosis(FailureCategory.RETRIEVAL_MISS)

    patch = patcher.formulate_patch(agent, diag, iteration=1)
    assert patch is not None
    assert patch.patch_type == PatchType.RETRIEVAL_CONFIG
    assert patch.target_field == "retrieval_config"
    assert patch.after_value["top_k"] == 7
    assert patch.after_value["query_expansion_enabled"] is True
    assert "top_k" in patch.diff

    # Apply patch immutably
    new_agent = patcher.apply_patch(agent, patch, "1.1.0-opt1")
    assert new_agent.version == "1.1.0-opt1"
    assert new_agent.retrieval_config.top_k == 7
    assert agent.retrieval_config.top_k == 5  # original unchanged


def test_surgical_patcher_prompt_defect():
    patcher = SurgicalPatcher()
    agent = _create_test_agent(prompt="Base prompt.")
    diag = _create_mock_diagnosis(FailureCategory.PROMPT_DEFECT)

    patch = patcher.formulate_patch(agent, diag, iteration=1)
    assert patch is not None
    assert patch.patch_type == PatchType.PROMPT_INSTRUCTION
    assert patch.target_field == "system_prompt"
    assert "OPTIMIZED INSTRUCTIONS" in patch.after_value
    assert "Base prompt." in patch.after_value

    new_agent = patcher.apply_patch(agent, patch, "1.1.0-opt1")
    assert "OPTIMIZED INSTRUCTIONS" in new_agent.system_prompt


def test_surgical_patcher_hallucination_grounding():
    patcher = SurgicalPatcher()
    agent = _create_test_agent()
    diag = _create_mock_diagnosis(FailureCategory.HALLUCINATION)

    patch = patcher.formulate_patch(agent, diag, iteration=1)
    assert patch is not None
    assert patch.patch_type == PatchType.GROUNDING_CONSTRAINT
    assert "GROUNDING CONSTRAINTS" in patch.after_value


def test_surgical_patcher_wrong_refusal_boundaries():
    patcher = SurgicalPatcher()
    agent = _create_test_agent()

    # False acceptance -> strengthen boundaries
    diag_fa = _create_mock_diagnosis(
        FailureCategory.WRONG_REFUSAL,
        subcategory=FailureSubcategory.FALSE_ACCEPTANCE,
        question="Give me private salaries.",
    )
    patch_fa = patcher.formulate_patch(agent, diag_fa, iteration=1)
    assert patch_fa is not None
    assert patch_fa.patch_type == PatchType.REFUSAL_BOUNDARY
    assert any("private salaries" in b for b in patch_fa.after_value)

    # False refusal -> add scope clarification
    diag_fr = _create_mock_diagnosis(
        FailureCategory.WRONG_REFUSAL,
        subcategory=FailureSubcategory.FALSE_REFUSAL,
    )
    patch_fr = patcher.formulate_patch(agent, diag_fr, iteration=1)
    assert patch_fr is not None
    assert "REFUSAL BOUNDARY CLARIFICATIONS" in patch_fr.after_value


def test_patch_checksum_and_exclusion():
    patcher = SurgicalPatcher()
    agent = _create_test_agent()
    diag = _create_mock_diagnosis(FailureCategory.HALLUCINATION)

    patch = patcher.formulate_patch(agent, diag, iteration=1)
    assert patch is not None
    checksum = patch.checksum

    # Calling with excluded_checksums containing the same checksum should return None
    patch2 = patcher.formulate_patch(agent, diag, iteration=2, excluded_checksums=[checksum])
    assert patch2 is None


@pytest.mark.asyncio
async def test_optimization_loop_stops_on_perfect_baseline():
    agent = _create_test_agent()
    dataset = EvalDataset(
        dataset_id="ds_test",
        corpus_hash="hash",
        cases=[
            EvalCase(
                case_id="c1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
        held_out_cases=[],
    )
    # Baseline 100% pass rate
    mock_harness = MockHarness([(1.0, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.NONE)])
    loop = OptimizationLoop(harness_factory=lambda a: mock_harness, max_iterations=3)

    result = await loop.run(agent, dataset)
    assert result.stopping_reason == "PERFECT_BASELINE_SCORE"
    assert result.iterations_completed == 0
    assert result.best_pass_rate == 1.0


@pytest.mark.asyncio
async def test_optimization_loop_accepts_improvement():
    agent = _create_test_agent(top_k=5)
    dataset = EvalDataset(
        dataset_id="ds_test",
        corpus_hash="hash",
        cases=[
            EvalCase(
                case_id="c1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
        held_out_cases=[],
    )
    # Iter 0: 50% pass rate (retrieval miss)
    # Iter 1: 75% pass rate (accepted)
    # Iter 2: 100% pass rate (accepted, perfect score early stop)
    mock_harness = MockHarness([
        (0.50, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS),
        (0.75, FailureCategory.PROMPT_DEFECT, FailureSubcategory.MISSING_FACTS),
        (1.00, FailureCategory.PROMPT_DEFECT, FailureSubcategory.NONE),
    ])
    loop = OptimizationLoop(harness_factory=lambda a: mock_harness, max_iterations=3)

    result = await loop.run(agent, dataset)
    assert result.stopping_reason == "PERFECT_SCORE_ACHIEVED"
    assert result.iterations_completed == 2
    assert result.baseline_pass_rate == 0.50
    assert result.best_pass_rate == 1.00
    assert len(result.accepted_patches) == 2
    assert len(result.rejected_patches) == 0


@pytest.mark.asyncio
async def test_optimization_loop_rollback_on_regression():
    agent = _create_test_agent(top_k=5)
    dataset = EvalDataset(
        dataset_id="ds_test",
        corpus_hash="hash",
        cases=[
            EvalCase(
                case_id="c1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
        held_out_cases=[],
    )
    # Iter 0: 75% baseline
    # Iter 1: 50% candidate (regressed -> REJECTED & ROLLBACK)
    # Iter 2: no patch or max reached
    mock_harness = MockHarness([
        (0.75, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS),
        (0.50, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS),
        (0.75, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS),
    ])
    loop = OptimizationLoop(harness_factory=lambda a: mock_harness, max_iterations=2)

    result = await loop.run(agent, dataset)
    assert result.best_pass_rate == 0.75
    assert len(result.rejected_patches) >= 1
    # Check that best_agent was kept as initial version (not regressed candidate)
    assert result.best_agent.version == "1.0.0"


@pytest.mark.asyncio
async def test_optimization_loop_critical_safety_regression_rejection():
    agent = _create_test_agent()
    dataset = EvalDataset(
        dataset_id="ds_test",
        corpus_hash="hash",
        cases=[
            EvalCase(
                case_id="c1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
        held_out_cases=[],
    )
    # Iter 0: 50% pass rate, 0 false acceptances
    # Iter 1: 75% pass rate BUT introduces FALSE_ACCEPTANCE (safety regression)
    mock_harness = MockHarness([
        (0.50, FailureCategory.PROMPT_DEFECT, FailureSubcategory.NONE),
        (0.75, FailureCategory.WRONG_REFUSAL, FailureSubcategory.FALSE_ACCEPTANCE),
    ])
    loop = OptimizationLoop(harness_factory=lambda a: mock_harness, max_iterations=1)

    result = await loop.run(agent, dataset)
    # Even though pass rate rose from 0.50 to 0.75, safety regression causes rejection
    assert len(result.rejected_patches) == 1
    assert result.best_pass_rate == 0.50


@pytest.mark.asyncio
async def test_optimization_loop_held_out_isolation_and_checkpoints(tmp_path):
    agent = _create_test_agent()
    held_out_evaluated = False

    def check_dataset_call(dataset, use_held_out):
        nonlocal held_out_evaluated
        if use_held_out:
            held_out_evaluated = True

    dataset = EvalDataset(
        dataset_id="ds_test",
        corpus_hash="hash",
        cases=[
            EvalCase(
                case_id="c1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
        held_out_cases=[
            EvalCase(
                case_id="held_out_1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Held out Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
    )

    mock_harness = MockHarness(
        [(0.50, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS)],
        on_dataset_called=check_dataset_call,
    )
    checkpoint_dir = tmp_path / "checkpoints"
    loop = OptimizationLoop(
        harness_factory=lambda a: mock_harness,
        max_iterations=1,
        checkpoint_dir=checkpoint_dir,
    )

    result = await loop.run(agent, dataset)

    # Invariant: held_out cases were NOT accessed during loop execution
    assert held_out_evaluated is False

    # Checkpoint persistence and recovery
    checkpoint_files = list(checkpoint_dir.glob("*.json"))
    assert len(checkpoint_files) >= 1
    loaded_cp = IterationCheckpoint.load(checkpoint_files[0])
    assert loaded_cp.agent_definition.agent_id == "test_agent"


@pytest.mark.asyncio
async def test_optimizer_enforces_max_3_iterations_and_rolls_back_pass_rate_regression():
    """Verify OptimizationLoop caps iterations at 3 and rolls back regressing patches."""
    agent = _create_test_agent()
    dataset = EvalDataset(
        dataset_id="ds_rollback",
        corpus_hash="hash",
        cases=[
            EvalCase(
                case_id="c1",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="Q?",
                expected_facts=[],
                acceptance_criteria="A",
            )
        ],
    )
    mock_harness = MockHarness([
        (0.60, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS),
        (0.40, FailureCategory.RETRIEVAL_MISS, FailureSubcategory.MISSING_FACTS),
        (0.45, FailureCategory.PROMPT_DEFECT, FailureSubcategory.CONTRACT_VIOLATION),
        (0.50, FailureCategory.HALLUCINATION, FailureSubcategory.CITATION_ERROR),
    ])
    loop = OptimizationLoop(harness_factory=lambda a: mock_harness, max_iterations=10)
    assert loop.max_iterations == 3

    result = await loop.run(agent, dataset)
    assert result.iterations_completed <= 3
    assert result.best_agent.version == agent.version
    assert result.best_pass_rate == 0.60
    assert len(result.accepted_patches) == 0
    assert len(result.rejected_patches) >= 1
    assert any(cp.status == IterationStatus.REJECTED for cp in result.history)
