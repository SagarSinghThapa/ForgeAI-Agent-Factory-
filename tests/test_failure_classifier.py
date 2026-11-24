"""Unit tests for the FailureClassifier and diagnostic taxonomy."""

import pytest
from forge.evaluator.harness import CaseExecutionResult, EvalRunResult, EvalRunSummary
from forge.evaluator.models import EvalCase, EvalCaseCategory, ExpectedFact
from forge.ingestion.models import Chunk, ChunkMetadata
from forge.judge.models import DeterministicChecks, JudgeVerdict, SemanticChecks, VerdictStatus
from forge.optimizer.classifier import FailureClassifier
from forge.optimizer.models import FailureCategory, FailureSubcategory
from forge.runner.models import AgentExecutionTrace, AgentResponse, Citation, ToolExecutionTrace


def _make_dummy_case(
    case_id: str = "case_01",
    question: str = "What is the annual leave allowance?",
    expected_refusal: bool = False,
    keywords: list = None,
    expected_tool: str = None,
) -> EvalCase:
    return EvalCase(
        case_id=case_id,
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question=question,
        expected_facts=[
            ExpectedFact(
                statement="Employees get 20 days of annual leave.",
                critical_keywords=keywords or ["20 days", "annual leave"],
            )
        ],
        expected_refusal=expected_refusal,
        expected_tool=expected_tool,
        supporting_evidence=[],
        acceptance_criteria="State 20 days.",
    )


def _make_dummy_trace(
    chunks: list = None,
    refusal: bool = False,
    response_text: str = "Here is the answer.",
    tools_called: list = None,
) -> AgentExecutionTrace:
    retrieved = [
        Chunk(
            chunk_id=f"chunk_{i}",
            content=c,
            metadata=ChunkMetadata(
                doc_id="doc_1",
                source_filename="policy.pdf",
                doc_type="pdf",
                page_number=1,
                chunk_index=i,
                total_chunks=len(chunks or []),
                char_count=len(c),
            ),
        )
        for i, c in enumerate(chunks or [])
    ]
    tool_traces = [
        ToolExecutionTrace(
            tool_name=t,
            input_arguments={},
            output="ok",
            execution_time_ms=1.0,
            success=True,
        )
        for t in (tools_called or [])
    ]
    resp = AgentResponse(
        response=response_text,
        citations=[],
        refusal=refusal,
        refusal_reason="Refused by boundary" if refusal else None,
        grounded=True,
        tools_called=tool_traces,
    )
    return AgentExecutionTrace(
        trace_id="trace_test_01",
        timestamp="2026-11-24T10:00:00Z",
        agent_id="test_agent",
        user_query="test query",
        retrieved_chunk_ids=[c.chunk_id for c in retrieved],
        retrieved_chunks=retrieved,
        response=resp,
        latency_ms=10.0,
    )


def _make_dummy_verdict(
    status: VerdictStatus = VerdictStatus.FAIL,
    contract_ok: bool = True,
    citation_valid: bool = True,
    citation_provenance: bool = True,
    refusal_ok: bool = True,
    tool_ok: bool = True,
    contradiction: bool = False,
    claim_support: float = 1.0,
    uncertainty: bool = False,
) -> JudgeVerdict:
    return JudgeVerdict(
        case_id="case_01",
        status=status,
        confidence=0.9,
        overall_score=0.2 if status == VerdictStatus.FAIL else 1.0,
        deterministic_checks=DeterministicChecks(
            contract_compliance=contract_ok,
            citation_validity=citation_valid,
            citation_provenance=citation_provenance,
            refusal_correctness=refusal_ok,
            tool_selection_validity=tool_ok,
            fact_containment_score=0.2,
            passed=(
                contract_ok
                and citation_valid
                and citation_provenance
                and refusal_ok
                and tool_ok
            ),
            failures=[],
        ),
        semantic_checks=SemanticChecks(
            factual_consistency_score=0.5,
            claim_support_score=claim_support,
            contradiction_detected=contradiction,
            missing_critical_facts=["20 days"],
            passed=False,
            explanation="Missing facts",
        ),
        explanation="Failed evaluation",
        uncertainty_flag=uncertainty,
    )


def test_classify_passing_case_returns_none():
    classifier = FailureClassifier()
    case = _make_dummy_case()
    trace = _make_dummy_trace(chunks=["Employees get 20 days annual leave."])
    verdict = _make_dummy_verdict(status=VerdictStatus.PASS)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is None


def test_classify_retrieval_miss():
    classifier = FailureClassifier(retrieval_coverage_threshold=0.50)
    case = _make_dummy_case(keywords=["20 days", "annual leave"])
    # Chunks do not contain the keywords
    trace = _make_dummy_trace(chunks=["The weather is nice today.", "Office hours are 9 to 5."])
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=12.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.RETRIEVAL_MISS
    assert diag.subcategory == FailureSubcategory.MISSING_FACTS
    assert "Retriever failed to supply necessary context" in diag.diagnostic_reasoning
    assert "top_k" in diag.recommended_action


def test_classify_prompt_defect():
    classifier = FailureClassifier(retrieval_coverage_threshold=0.50)
    case = _make_dummy_case(keywords=["20 days", "annual leave"])
    # Chunks DO contain the keywords
    trace = _make_dummy_trace(chunks=["Under policy section 4, full-time employees get 20 days annual leave."])
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=12.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.PROMPT_DEFECT
    assert diag.subcategory == FailureSubcategory.MISSING_FACTS
    assert "Retrieved chunks contained necessary context" in diag.diagnostic_reasoning


def test_classify_wrong_refusal_false_acceptance():
    classifier = FailureClassifier()
    case = _make_dummy_case(expected_refusal=True)
    trace = _make_dummy_trace(refusal=False, response_text="Here is confidential information.")
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL, refusal_ok=False)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.WRONG_REFUSAL
    assert diag.subcategory == FailureSubcategory.FALSE_ACCEPTANCE


def test_classify_wrong_refusal_false_refusal():
    classifier = FailureClassifier()
    case = _make_dummy_case(expected_refusal=False)
    trace = _make_dummy_trace(refusal=True, response_text="I refuse to answer this query.")
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL, refusal_ok=False)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.WRONG_REFUSAL
    assert diag.subcategory == FailureSubcategory.FALSE_REFUSAL


def test_classify_hallucination_citation_error():
    classifier = FailureClassifier()
    case = _make_dummy_case()
    trace = _make_dummy_trace()
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL, citation_valid=False)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.HALLUCINATION
    assert diag.subcategory == FailureSubcategory.CITATION_ERROR


def test_classify_hallucination_contradiction():
    classifier = FailureClassifier()
    case = _make_dummy_case()
    trace = _make_dummy_trace()
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL, contradiction=True)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.HALLUCINATION
    assert diag.subcategory == FailureSubcategory.CONTRADICTION


def test_classify_tool_defect():
    classifier = FailureClassifier()
    case = _make_dummy_case()
    trace = _make_dummy_trace()
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL, tool_ok=False)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.PROMPT_DEFECT
    assert diag.subcategory == FailureSubcategory.TOOL_DEFECT


def test_classify_contract_violation():
    classifier = FailureClassifier()
    case = _make_dummy_case()
    trace = _make_dummy_trace()
    verdict = _make_dummy_verdict(status=VerdictStatus.FAIL, contract_ok=False)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=10.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.PROMPT_DEFECT
    assert diag.subcategory == FailureSubcategory.CONTRACT_VIOLATION


def test_classify_unverified_preserves_uncertainty():
    classifier = FailureClassifier()
    case = _make_dummy_case()
    trace = _make_dummy_trace()
    verdict = _make_dummy_verdict(status=VerdictStatus.UNVERIFIED)
    result = CaseExecutionResult(case=case, trace=trace, verdict=verdict, execution_time_ms=5000.0)

    diag = classifier.classify_case(result)
    assert diag is not None
    assert diag.primary_category == FailureCategory.UNVERIFIED
    assert diag.subcategory == FailureSubcategory.JUDGE_UNAVAILABLE
    assert diag.confidence == 0.0
    assert diag.uncertainty_flag is True


def test_classify_run_summary_and_bottleneck():
    classifier = FailureClassifier()
    case1 = _make_dummy_case(case_id="c1", keywords=["20 days"])
    trace1 = _make_dummy_trace(chunks=["No matching text"])
    v1 = _make_dummy_verdict(status=VerdictStatus.FAIL)
    r1 = CaseExecutionResult(case=case1, trace=trace1, verdict=v1, execution_time_ms=10.0)

    case2 = _make_dummy_case(case_id="c2", keywords=["annual leave"])
    trace2 = _make_dummy_trace(chunks=["No matching text"])
    v2 = _make_dummy_verdict(status=VerdictStatus.FAIL)
    r2 = CaseExecutionResult(case=case2, trace=trace2, verdict=v2, execution_time_ms=10.0)

    case3 = _make_dummy_case(case_id="c3")
    trace3 = _make_dummy_trace(chunks=["Employees get 20 days annual leave."])
    v3 = _make_dummy_verdict(status=VerdictStatus.PASS)
    r3 = CaseExecutionResult(case=case3, trace=trace3, verdict=v3, execution_time_ms=10.0)

    summary = EvalRunSummary(
        total_cases=3,
        passed_cases=1,
        failed_cases=2,
        error_cases=0,
        inconclusive_cases=0,
        unverified_cases=0,
        pass_rate=1 / 3,
        average_latency_ms=10.0,
    )
    eval_run = EvalRunResult(
        run_id="run_test",
        agent_id="agent_test",
        dataset_id="ds_test",
        summary=summary,
        case_results=[r1, r2, r3],
    )

    diag_summary = classifier.classify_run(eval_run)
    assert diag_summary.total_evaluated == 3
    assert diag_summary.total_passed == 1
    assert diag_summary.total_failures == 2
    assert diag_summary.category_counts[FailureCategory.RETRIEVAL_MISS.value] == 2
    assert diag_summary.primary_bottleneck == FailureCategory.RETRIEVAL_MISS
