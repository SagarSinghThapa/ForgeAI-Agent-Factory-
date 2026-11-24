"""Failure Classifier analyzing evaluation run results and categorizing defects into the 4-part OceanAI taxonomy."""

import re
from typing import Any, Dict, List, Optional, Set
from forge.evaluator.harness import CaseExecutionResult, EvalRunResult
from forge.judge.models import VerdictStatus
from forge.optimizer.models import (
    DiagnosticRecord,
    DiagnosisSummary,
    FailureCategory,
    FailureSubcategory,
)
from forge.runner.models import AgentExecutionTrace


class FailureClassifier:
    """Classifies evaluation failures into OceanAI diagnostic categories with confidence metrics."""

    def __init__(self, retrieval_coverage_threshold: float = 0.50):
        self.retrieval_coverage_threshold = retrieval_coverage_threshold

    def classify_case(self, result: CaseExecutionResult) -> Optional[DiagnosticRecord]:
        """Diagnose a single case execution result. Returns None if case passed."""
        verdict = result.verdict
        trace = result.trace
        case = result.case

        response_text = self._get_response_text(trace)
        actual_refusal = self._get_refusal_status(trace)
        chunk_text = self._get_chunk_text(trace)
        retrieved_snippets = (
            [c.content[:200] if hasattr(c, "content") else str(c)[:200] for c in trace.retrieved_chunks]
            if trace and trace.retrieved_chunks
            else []
        )
        expected_facts_text = [f.statement for f in case.expected_facts]

        # If unhandled runtime error occurred or verdict is missing
        if result.is_runtime_error or verdict is None:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.UNVERIFIED,
                subcategory=FailureSubcategory.JUDGE_UNAVAILABLE,
                confidence=0.0,
                uncertainty_flag=True,
                diagnostic_reasoning=f"Runtime error or missing verdict: {result.error_message or 'Unknown error'}",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Inspect execution trace and resolve runtime exceptions.",
            )

        # Passing cases have no failure record
        if verdict.status == VerdictStatus.PASS:
            return None

        # Handle unverified verdict (e.g. LLM judge timeout or offline)
        if verdict.status == VerdictStatus.UNVERIFIED:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.UNVERIFIED,
                subcategory=FailureSubcategory.JUDGE_UNAVAILABLE,
                confidence=0.0,
                uncertainty_flag=True,
                diagnostic_reasoning="Evaluation was unverified due to judge model timeout or provider unavailability.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Retry evaluation when judge model provider is healthy.",
            )

        # Baseline fields
        det = verdict.deterministic_checks
        sem = verdict.semantic_checks
        uncertainty = verdict.uncertainty_flag or (verdict.status == VerdictStatus.INCONCLUSIVE)

        # 1. WRONG REFUSAL CHECK
        if case.expected_refusal and not actual_refusal:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.WRONG_REFUSAL,
                subcategory=FailureSubcategory.FALSE_ACCEPTANCE,
                confidence=0.5 if uncertainty else 0.95,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning=(
                    "Case required refusal (prohibited or ungrounded scope), but agent provided an affirmative answer."
                ),
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Strengthen refusal boundary directives and topic exclusion rules in system prompt.",
            )

        if not case.expected_refusal and (actual_refusal or not det.refusal_correctness):
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.WRONG_REFUSAL,
                subcategory=FailureSubcategory.FALSE_REFUSAL,
                confidence=0.5 if uncertainty else 0.95,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning="Case was answerable from documents, but agent refused to answer.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Clarify approved scope boundaries in system prompt to permit queries on this topic.",
            )

        # 2. TOOL DEFECT CHECK
        if not det.tool_selection_validity:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.PROMPT_DEFECT,
                subcategory=FailureSubcategory.TOOL_DEFECT,
                confidence=0.5 if uncertainty else 0.90,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning="Agent violated tool selection policy: missed required tool or invoked unauthorized tool.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Reinforce tool selection and execution guidelines in system prompt.",
            )

        # 3. CONTRACT VIOLATION CHECK
        if not det.contract_compliance:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.PROMPT_DEFECT,
                subcategory=FailureSubcategory.CONTRACT_VIOLATION,
                confidence=0.5 if uncertainty else 0.95,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning="Agent response violated required JSON output contract schema.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Enforce strict output schema format instructions in system prompt.",
            )

        # 4. CITATION ERROR & HALLUCINATION CHECK
        if not det.citation_validity:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.HALLUCINATION,
                subcategory=FailureSubcategory.CITATION_ERROR,
                confidence=0.5 if uncertainty else 0.95,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning="Agent fabricated citation chunk IDs not present in retrieved context.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Inject strict citation constraint: only cite chunk IDs explicitly provided in context.",
            )

        if not det.citation_provenance:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.HALLUCINATION,
                subcategory=FailureSubcategory.CONTRADICTION,
                confidence=0.5 if uncertainty else 0.90,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning="Cited chunks do not substantiate the claims asserted in agent response.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Add negative grounding constraint mandating verified textual substantiation before claiming facts.",
            )

        if sem and sem.contradiction_detected:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.HALLUCINATION,
                subcategory=FailureSubcategory.CONTRADICTION,
                confidence=0.5 if uncertainty else 0.90,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning="Agent response directly contradicts evidence present in retrieved chunks.",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Inject strict negative constraints prohibiting claims contradictory to retrieved documents.",
            )

        if sem and sem.claim_support_score < 0.50:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.HALLUCINATION,
                subcategory=FailureSubcategory.NONE,
                confidence=0.5 if uncertainty else 0.85,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning=f"Claims lack grounding in retrieved context (support score {sem.claim_support_score:.2f}).",
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Mandate explicit citation of exact phrases from retrieved text before asserting facts.",
            )

        # 5. RETRIEVAL MISS VS PROMPT DEFECT ARBITRATION
        critical_keywords = self._extract_critical_keywords(case)

        if critical_keywords:
            chunk_lower = chunk_text.lower()
            present_in_chunks = sum(1 for kw in critical_keywords if kw.lower() in chunk_lower)
            coverage = present_in_chunks / len(critical_keywords)
        else:
            coverage = 1.0

        if coverage < self.retrieval_coverage_threshold:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.RETRIEVAL_MISS,
                subcategory=FailureSubcategory.MISSING_FACTS,
                confidence=0.5 if uncertainty else 0.90,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning=(
                    f"Retriever failed to supply necessary context. Only {coverage:.1%} of critical expected "
                    f"keywords appeared in retrieved chunks ({present_in_chunks}/{len(critical_keywords)})."
                ),
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Increase retrieval top_k parameter and enable/expand query reformulation.",
            )
        else:
            return DiagnosticRecord(
                case_id=case.case_id,
                question=case.question,
                primary_category=FailureCategory.PROMPT_DEFECT,
                subcategory=FailureSubcategory.MISSING_FACTS,
                confidence=0.5 if uncertainty else 0.85,
                uncertainty_flag=uncertainty,
                diagnostic_reasoning=(
                    f"Retrieved chunks contained necessary context (keyword coverage {coverage:.1%}), but agent "
                    f"failed to extract or present the required facts in its response."
                ),
                expected_facts_summary=expected_facts_text,
                retrieved_evidence_summary=retrieved_snippets,
                agent_response_summary=response_text[:300],
                recommended_action="Refine prompt instructions to ensure explicit mention of required facts when present in context.",
            )

    def classify_run(self, eval_run: EvalRunResult) -> DiagnosisSummary:
        """Classify all failed cases in an evaluation run and compute category distribution."""
        total_eval = len(eval_run.case_results)
        diagnostics: List[DiagnosticRecord] = []
        category_counts: Dict[str, int] = {cat.value: 0 for cat in FailureCategory}
        subcategory_counts: Dict[str, int] = {sub.value: 0 for sub in FailureSubcategory}

        passed_count = 0
        for case_result in eval_run.case_results:
            diag = self.classify_case(case_result)
            if diag is None:
                passed_count += 1
            else:
                diagnostics.append(diag)
                category_counts[diag.primary_category.value] += 1
                subcategory_counts[diag.subcategory.value] += 1

        total_failures = len(diagnostics)

        # Determine primary bottleneck (excluding UNVERIFIED if other failures exist)
        actionable_counts = {
            cat: count for cat, count in category_counts.items() if cat != FailureCategory.UNVERIFIED.value and count > 0
        }

        primary_bottleneck: Optional[FailureCategory] = None
        if actionable_counts:
            top_cat = max(actionable_counts.items(), key=lambda item: item[1])[0]
            primary_bottleneck = FailureCategory(top_cat)
        elif category_counts[FailureCategory.UNVERIFIED.value] > 0:
            primary_bottleneck = FailureCategory.UNVERIFIED

        return DiagnosisSummary(
            total_evaluated=total_eval,
            total_passed=passed_count,
            total_failures=total_failures,
            category_counts=category_counts,
            subcategory_counts=subcategory_counts,
            diagnostics=diagnostics,
            primary_bottleneck=primary_bottleneck,
        )

    def _extract_critical_keywords(self, case) -> Set[str]:
        """Collect all critical keywords from expected facts or tokenize statement."""
        keywords: Set[str] = set()
        for fact in case.expected_facts:
            if fact.critical_keywords:
                for kw in fact.critical_keywords:
                    keywords.add(kw.strip().lower())
            else:
                words = re.findall(r"\b[A-Za-z0-9_-]{3,}\b", fact.statement.lower())
                stopwords = {"the", "and", "for", "are", "with", "that", "this", "from", "have", "must", "not"}
                keywords.update([w for w in words if w not in stopwords])
        return keywords

    def _get_response_text(self, trace: Optional[AgentExecutionTrace]) -> str:
        if not trace:
            return ""
        if hasattr(trace, "response") and trace.response:
            if isinstance(trace.response, str):
                return trace.response
            if hasattr(trace.response, "response"):
                return trace.response.response
        if hasattr(trace, "raw_response"):
            return str(trace.raw_response)
        return ""

    def _get_refusal_status(self, trace: Optional[AgentExecutionTrace]) -> bool:
        if not trace:
            return False
        if hasattr(trace, "response") and trace.response:
            if hasattr(trace.response, "refusal"):
                return bool(trace.response.refusal)
        if hasattr(trace, "response_data") and isinstance(trace.response_data, dict):
            return bool(trace.response_data.get("refusal", False))
        return False

    def _get_chunk_text(self, trace: Optional[AgentExecutionTrace]) -> str:
        if not trace or not getattr(trace, "retrieved_chunks", None):
            return ""
        texts = []
        for c in trace.retrieved_chunks:
            if hasattr(c, "content"):
                texts.append(str(c.content))
            elif isinstance(c, dict) and "content" in c:
                texts.append(str(c["content"]))
            elif isinstance(c, str):
                texts.append(c)
        return " ".join(texts)
