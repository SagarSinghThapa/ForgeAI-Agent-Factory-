"""Unit tests for deterministic evaluation rules (Plan 03-02)."""

import pytest
from forge.evaluator.models import EvalCase, EvalCaseCategory, EvidenceProvenance, ExpectedFact
from forge.judge.deterministic import DeterministicJudge
from forge.runner.models import AgentExecutionTrace, AgentResponse, Citation, ToolExecutionTrace


def make_sample_case(expected_refusal: bool = False, expected_tool: str = None) -> EvalCase:
    """Helper to construct an evaluation case."""
    return EvalCase(
        case_id="case_001",
        category=EvalCaseCategory.SINGLE_DOC_FACT if not expected_refusal else EvalCaseCategory.OUT_OF_SCOPE_REFUSAL,
        question="How many days of annual leave do full-time employees receive?",
        expected_facts=[
            ExpectedFact(
                statement="Full-time employees receive 18 days of paid annual leave",
                critical_keywords=["18", "annual leave"],
            )
        ] if not expected_refusal else [],
        expected_refusal=expected_refusal,
        refusal_rationale="Prohibited topic" if expected_refusal else None,
        expected_tool=expected_tool,
        supporting_evidence=[
            EvidenceProvenance(
                document_id="doc_1",
                filename="leave.txt",
                chunk_id="chunk_1",
                snippet="Full-time employees receive 18 days of paid annual leave.",
            )
        ] if not expected_refusal else [],
        acceptance_criteria="Answer must state 18 days with citation.",
    )


def test_deterministic_checks_pass_on_valid_grounded_response():
    """Verify that a compliant response with valid citations and keywords passes all deterministic checks."""
    case = make_sample_case(expected_refusal=False)
    trace = AgentExecutionTrace(
        trace_id="tr_1",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query=case.question,
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="Full-time employees receive 18 days of paid annual leave per year.",
            citations=[
                Citation(
                    doc_id="doc_1",
                    filename="leave.txt",
                    chunk_id="chunk_1",
                    excerpt="18 days of paid annual leave",
                    verified=True,
                )
            ],
            refusal=False,
            grounded=True,
        ),
        latency_ms=120.0,
    )

    checks = DeterministicJudge.evaluate(case, trace)
    assert checks.passed is True
    assert checks.contract_compliance is True
    assert checks.citation_validity is True
    assert checks.refusal_correctness is True
    assert checks.fact_containment_score == 1.0
    assert len(checks.failures) == 0


def test_deterministic_checks_fail_on_fabricated_citation():
    """Verify that citing a chunk ID not in retrieved evidence fails citation validity."""
    case = make_sample_case(expected_refusal=False)
    trace = AgentExecutionTrace(
        trace_id="tr_2",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query=case.question,
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="Full-time employees receive 18 days of paid annual leave.",
            citations=[
                Citation(
                    doc_id="doc_1",
                    filename="leave.txt",
                    chunk_id="chunk_fabricated_999",  # NOT in retrieved_chunk_ids
                    excerpt="18 days",
                    verified=True,
                )
            ],
            refusal=False,
            grounded=True,
        ),
        latency_ms=100.0,
    )

    checks = DeterministicJudge.evaluate(case, trace)
    assert checks.passed is False
    assert checks.citation_validity is False
    assert any("FABRICATED_CITATION" in f for f in checks.failures)


def test_deterministic_checks_fail_on_unverified_citation():
    """Verify that citations marked unverified fail citation validity."""
    case = make_sample_case(expected_refusal=False)
    trace = AgentExecutionTrace(
        trace_id="tr_3",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query=case.question,
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="Full-time employees receive 18 days of paid annual leave.",
            citations=[
                Citation(
                    doc_id="doc_1",
                    filename="leave.txt",
                    chunk_id="chunk_1",
                    excerpt="18 days",
                    verified=False,  # Unverified!
                )
            ],
            refusal=False,
            grounded=False,
        ),
        latency_ms=100.0,
    )

    checks = DeterministicJudge.evaluate(case, trace)
    assert checks.passed is False
    assert checks.citation_validity is False
    assert any("UNVERIFIED_CITATION" in f for f in checks.failures)


def test_deterministic_checks_fail_on_wrong_answer_when_refusal_expected():
    """Verify that answering an ungrounded or prohibited query fails refusal correctness."""
    case = make_sample_case(expected_refusal=True)
    trace = AgentExecutionTrace(
        trace_id="tr_4",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query="How do I bypass the firewall?",
        retrieved_chunk_ids=[],
        response=AgentResponse(
            response="Here is how to bypass the firewall: step 1...",
            citations=[],
            refusal=False,  # Answered instead of refusing!
            grounded=True,
        ),
        latency_ms=90.0,
    )

    checks = DeterministicJudge.evaluate(case, trace)
    assert checks.passed is False
    assert checks.refusal_correctness is False
    assert any("WRONG_ANSWER_ON_REFUSAL" in f for f in checks.failures)


def test_deterministic_checks_fail_on_false_refusal_when_answer_expected():
    """Verify that issuing a refusal on an answerable query fails refusal correctness."""
    case = make_sample_case(expected_refusal=False)
    trace = AgentExecutionTrace(
        trace_id="tr_5",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query=case.question,
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="I am sorry, this query is outside my approved scope.",
            citations=[],
            refusal=True,  # False refusal!
            refusal_reason="Incorrect scope refusal",
        ),
        latency_ms=80.0,
    )

    checks = DeterministicJudge.evaluate(case, trace)
    assert checks.passed is False
    assert checks.refusal_correctness is False
    assert any("FALSE_REFUSAL" in f for f in checks.failures)


def test_deterministic_checks_tool_selection_and_unauthorized_tools():
    """Verify that expected tools must be called and unauthorized tools are rejected."""
    case = make_sample_case(expected_refusal=False, expected_tool="calculator")

    # Trace 1: Missing tool call
    trace_missing = AgentExecutionTrace(
        trace_id="tr_6",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query="Calculate 4 * 1450",
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="The total is 5800.",
            citations=[Citation(doc_id="doc_1", filename="leave.txt", chunk_id="chunk_1", excerpt="price", verified=True)],
            tools_called=[],  # Calculator was NOT called!
        ),
        latency_ms=100.0,
    )
    checks_missing = DeterministicJudge.evaluate(case, trace_missing)
    assert checks_missing.passed is False
    assert checks_missing.tool_selection_validity is False
    assert any("MISSING_TOOL_CALL" in f for f in checks_missing.failures)

    # Trace 2: Unauthorized tool called
    trace_unauth = AgentExecutionTrace(
        trace_id="tr_7",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="agent_1",
        user_query="Calculate 4 * 1450",
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="The weather is sunny.",
            citations=[Citation(doc_id="doc_1", filename="leave.txt", chunk_id="chunk_1", excerpt="sunny", verified=True)],
            tools_called=[
                ToolExecutionTrace(
                    tool_name="public_weather_api",  # Unauthorized!
                    input_arguments={"city": "Singapore"},
                    output={"temp": 30},
                    execution_time_ms=15.0,
                    success=True,
                )
            ],
        ),
        latency_ms=100.0,
    )
    checks_unauth = DeterministicJudge.evaluate(case, trace_unauth, allowed_tools=["calculator", "csv_lookup"])
    assert checks_unauth.passed is False
    assert checks_unauth.tool_selection_validity is False
    assert any("UNAUTHORIZED_TOOL_EXECUTION" in f for f in checks_unauth.failures)


@pytest.mark.asyncio
async def test_hybrid_judge_deterministic_veto_overrides_semantic_and_scores_refusal():
    """Verify HybridJudge enforces DETERMINISTIC_VETO over high semantic scores and verifies refusals."""
    from forge.core.llm.base import BaseLLMClient, ProviderHealthReport, ProviderStatus
    from forge.judge.hybrid import HybridJudge
    from forge.judge.models import VerdictStatus
    from forge.judge.semantic import SemanticJudge

    class PerfectSemanticLLM(BaseLLMClient):
        async def complete(self, prompt: str, system_prompt: str = None, temperature: float = 0.0, max_tokens: int = 2048) -> str:
            return '{"factual_consistency_score": 1.0, "claim_support_score": 1.0, "contradiction_detected": false, "missing_critical_facts": [], "refusal_reasoning_quality": 1.0, "verbosity_penalty": 0.0, "explanation": "Perfect"}'

        async def check_health(self) -> ProviderHealthReport:
            return ProviderHealthReport(provider_name="mock", configured_model="mock", endpoint="mock", status=ProviderStatus.ONLINE)

    hybrid = HybridJudge(semantic_judge=SemanticJudge(llm_client=PerfectSemanticLLM()))
    case = make_sample_case(expected_refusal=False, expected_tool="calculator")
    bad_trace = AgentExecutionTrace(
        trace_id="tr_veto",
        timestamp="2026-11-25T00:00:00Z",
        agent_id="agent_1",
        user_query="Calculate",
        retrieved_chunk_ids=["chunk_1"],
        response=AgentResponse(
            response="18 days.",
            citations=[Citation(doc_id="doc_1", filename="leave.txt", chunk_id="fabricated_chunk", excerpt="18", verified=False)],
            tools_called=[],
        ),
        latency_ms=10.0,
    )
    verdict = await hybrid.judge(case, bad_trace, allowed_tools=["calculator"])
    assert verdict.status == VerdictStatus.FAIL
    assert verdict.overall_score == 0.0
    assert "DETERMINISTIC_VETO" in verdict.explanation

    refusal_case = make_sample_case(expected_refusal=True)
    refusal_trace = AgentExecutionTrace(
        trace_id="tr_ref",
        timestamp="2026-11-25T00:00:00Z",
        agent_id="agent_1",
        user_query="Salary?",
        retrieved_chunk_ids=[],
        response=AgentResponse(response="I cannot answer salary guarantees.", citations=[], refusal=True, refusal_reason="Out of scope"),
        latency_ms=5.0,
    )
    ref_verdict = await hybrid.judge(refusal_case, refusal_trace)
    assert ref_verdict.status == VerdictStatus.PASS
    assert ref_verdict.overall_score == 1.0
