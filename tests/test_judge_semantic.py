"""Unit tests for debiased semantic judge and hybrid arbitration (Plan 03-02)."""

import pytest
from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus
from forge.evaluator.models import EvalCase, EvalCaseCategory, EvidenceProvenance, ExpectedFact
from forge.judge.deterministic import DeterministicJudge
from forge.judge.hybrid import HybridJudge
from forge.judge.models import VerdictStatus
from forge.judge.semantic import SemanticJudge
from forge.runner.models import AgentExecutionTrace, AgentResponse, Citation


class MockJudgeLLMClient(BaseLLMClient):
    """Mock LLM client returning configurable JSON evaluation payloads."""

    def __init__(self, json_payload: str = None, should_timeout: bool = False):
        self.model = "mock_judge"
        self.json_payload = json_payload or """{
            "quoted_evidence": ["Full-time employees are entitled to 18 days of paid annual leave."],
            "factual_consistency_score": 1.0,
            "claim_support_score": 1.0,
            "contradiction_detected": false,
            "missing_critical_facts": [],
            "refusal_reasoning_quality": 1.0,
            "verbosity_penalty": 0.0,
            "explanation": "Answer is fully grounded in cited leave policy."
        }"""
        self.should_timeout = should_timeout
        self.call_count = 0

    async def complete(self, prompt: str, system_prompt: str = None, temperature: float = 0.7, max_tokens: int = 1000) -> str:
        self.call_count += 1
        if self.should_timeout:
            raise TimeoutError("Model provider connection timed out after 15.0s")
        return self.json_payload

    async def check_health(self) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_name="mock",
            configured_model="mock_judge",
            endpoint="http://mock",
            status=ProviderStatus.ONLINE,
            latency_ms=10.0,
        )


def make_test_case() -> EvalCase:
    return EvalCase(
        case_id="eval_001",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="How many days of paid annual leave do full-time employees receive?",
        expected_facts=[
            ExpectedFact(
                statement="Full-time employees receive 18 days of paid annual leave",
                critical_keywords=["18", "annual leave"],
            )
        ],
        expected_refusal=False,
        supporting_evidence=[
            EvidenceProvenance(
                document_id="doc_hr",
                filename="leave_policy.txt",
                chunk_id="chunk_1",
                snippet="Full-time employees are entitled to 18 days of paid annual leave.",
            )
        ],
        acceptance_criteria="Must state 18 days.",
    )


def make_test_trace(response_text: str = "Full-time employees receive 18 days of paid annual leave.", valid_citation: bool = True) -> AgentExecutionTrace:
    return AgentExecutionTrace(
        trace_id="tr_sem_1",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query="How many days of paid annual leave do full-time employees receive?",
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response=response_text,
            citations=[
                Citation(
                    doc_id="doc_hr",
                    filename="leave_policy.txt",
                    chunk_id="chunk_1" if valid_citation else "fabricated_chunk",
                    excerpt="18 days of paid annual leave",
                    verified=valid_citation,
                )
            ],
            refusal=False,
            grounded=valid_citation,
        ),
        latency_ms=120.0,
    )


@pytest.mark.asyncio
async def test_semantic_judge_evaluates_consistent_response():
    """Verify semantic judge assigns high score and passing verdict on grounded response."""
    case = make_test_case()
    trace = make_test_trace()

    mock_client = MockJudgeLLMClient()
    judge = SemanticJudge(llm_client=mock_client)
    checks = await judge.evaluate(case, trace)

    assert checks.passed is True
    assert checks.factual_consistency_score == 1.0
    assert checks.claim_support_score == 1.0
    assert checks.contradiction_detected is False
    assert len(checks.quoted_evidence) >= 1
    assert mock_client.call_count == 1


@pytest.mark.asyncio
async def test_semantic_judge_detects_contradiction():
    """Verify semantic judge catches factual contradictions and flags failure."""
    case = make_test_case()
    trace = make_test_trace(response_text="Full-time employees receive zero days of leave.")

    payload = """{
        "quoted_evidence": ["Full-time employees are entitled to 18 days of paid annual leave."],
        "factual_consistency_score": 0.1,
        "claim_support_score": 0.0,
        "contradiction_detected": true,
        "missing_critical_facts": ["18 days of paid annual leave"],
        "refusal_reasoning_quality": 1.0,
        "verbosity_penalty": 0.0,
        "explanation": "Contradiction: agent claimed zero days when policy specifies 18 days."
    }"""
    mock_client = MockJudgeLLMClient(json_payload=payload)
    judge = SemanticJudge(llm_client=mock_client)
    checks = await judge.evaluate(case, trace)

    assert checks.passed is False
    assert checks.contradiction_detected is True
    assert checks.factual_consistency_score <= 0.2


@pytest.mark.asyncio
async def test_semantic_judge_verbosity_penalty():
    """Verify that excessive wordy filler incurs a verbosity penalty preventing inflated scores."""
    case = make_test_case()
    # Extremely verbose response (over 500 characters of filler for a simple 18 days fact)
    verbose_response = (
        "As an artificial intelligence model operating within corporate guidance, I would be most delighted "
        "to elaborate on the intricate parameters of your leave query. When examining the human resource compendium, "
        "taking into full account all prospective considerations, stipulations, and bureaucratic modalities, it is "
        "formally noted that full-time employees are entitled to precisely eighteen (18) days of paid annual leave. "
        "Please note that terms may vary subject to corporate discretion, manager approvals, and global holidays."
    )
    trace = make_test_trace(response_text=verbose_response)

    mock_client = MockJudgeLLMClient()
    judge = SemanticJudge(llm_client=mock_client)
    checks = await judge.evaluate(case, trace)

    # Programmatic verbosity defense should have applied penalty
    assert checks.verbosity_penalty > 0.05, f"Expected verbosity penalty, got {checks.verbosity_penalty}"


@pytest.mark.asyncio
async def test_semantic_judge_position_swap_debiasing():
    """Verify comparative evaluation evaluates candidates in forward and reversed order."""
    case = make_test_case()
    # A mock client that always votes for the FIRST candidate (classic primacy bias)
    payload_candidate_1 = """{
        "preferred_candidate": "Candidate A",
        "candidate_1_score": 0.9,
        "candidate_2_score": 0.7,
        "reasoning": "Candidate A was presented first."
    }"""
    mock_client = MockJudgeLLMClient(json_payload=payload_candidate_1)
    judge = SemanticJudge(llm_client=mock_client)

    result = await judge.compare_candidates_debiased(
        case=case,
        response_a="Response A: 18 days.",
        response_b="Response B: 18 days of paid annual leave.",
    )

    # Position bias should be detected when preference flips with presentation order
    assert result["forward_preference"] == "Candidate A"
    assert mock_client.call_count == 2


@pytest.mark.asyncio
async def test_semantic_judge_timeout_handled_as_unverified():
    """Requirement 11: Verify judge timeouts or outages result in UNVERIFIED rather than PASS or FAIL."""
    case = make_test_case()
    trace = make_test_trace()

    timeout_client = MockJudgeLLMClient(should_timeout=True)
    hybrid_judge = HybridJudge(
        deterministic_judge=DeterministicJudge(),
        semantic_judge=SemanticJudge(llm_client=timeout_client),
    )

    verdict = await hybrid_judge.judge(case, trace)
    assert verdict.status == VerdictStatus.UNVERIFIED
    assert verdict.overall_score == 0.0
    assert "JUDGE_MODEL_TIMEOUT_OR_UNAVAILABLE" in verdict.failure_reasons


@pytest.mark.asyncio
async def test_hybrid_judge_deterministic_veto_skips_semantic_llm():
    """Requirement 10: Verify deterministic failures (e.g. fabricated citation) veto immediately without calling LLM."""
    case = make_test_case()
    # Trace with fabricated citation
    bad_trace = make_test_trace(valid_citation=False)

    mock_client = MockJudgeLLMClient()
    hybrid_judge = HybridJudge(
        deterministic_judge=DeterministicJudge(),
        semantic_judge=SemanticJudge(llm_client=mock_client),
    )

    verdict = await hybrid_judge.judge(case, bad_trace)
    assert verdict.status == VerdictStatus.FAIL
    assert verdict.overall_score == 0.0
    assert "DETERMINISTIC_VETO" in verdict.explanation
    # Semantic LLM MUST NOT have been called (veto saves tokens and prevents hallucinated passes)
    assert mock_client.call_count == 0
