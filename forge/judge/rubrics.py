"""Explicit scoring rubrics and evidence-first prompt templates for the semantic judge."""

from typing import Dict, List
from forge.evaluator.models import EvalCase
from forge.runner.models import AgentExecutionTrace


JUDGE_SYSTEM_PROMPT = """You are an independent, adversarial AI evaluation judge.
Your duty is to evaluate whether a generated agent's response is factually consistent, grounded in the provided source evidence, and compliant with acceptance criteria.

CRITICAL INSTRUCTIONS & BIAS CONTROLS:
1. EVIDENCE-FIRST MANDATE: Before rendering any numerical score, you MUST quote the exact supporting sentences from the evidence that corroborate or refute the response.
2. VERBOSITY CONTROL: Do NOT award higher scores to longer answers. Concise, direct answers that contain all required facts MUST receive a perfect score (1.0). Deduct penalties for wordy fluff, repetitive disclaimers, or extraneous ungrounded claims.
3. ADVERSARIAL ACCURACY: Check for subtle contradictions, numerical discrepancies, polarity mismatches (e.g. claiming a benefit is allowed when evidence says prohibited), and hallucinated citations.
4. INDEPENDENT JUDGMENT: You are an objective auditor. Do not assume claims are true unless explicitly substantiated by the provided evidence text.

You MUST respond strictly in valid JSON matching this schema:
{
  "quoted_evidence": ["exact sentence 1 from evidence", "exact sentence 2 from evidence"],
  "factual_consistency_score": 1.0,
  "claim_support_score": 1.0,
  "contradiction_detected": false,
  "missing_critical_facts": [],
  "refusal_reasoning_quality": 1.0,
  "verbosity_penalty": 0.0,
  "explanation": "concise explanation of verdict"
}
"""


def build_semantic_evaluation_prompt(case: EvalCase, trace: AgentExecutionTrace) -> str:
    """Build structured evaluation prompt presenting case, evidence, and agent response."""
    evidence_blocks: List[str] = []
    for i, ev in enumerate(case.supporting_evidence, 1):
        loc = f"p.{ev.page_number}" if ev.page_number else (f"row {ev.row_number}" if ev.row_number else f"chunk {ev.chunk_id}")
        evidence_blocks.append(f"[{i}] {ev.filename} ({loc}): \"{ev.snippet}\"")

    expected_facts_text = (
        "\n".join(f"- {f.statement} (Keywords: {', '.join(f.critical_keywords)})" for f in case.expected_facts)
        if case.expected_facts
        else "N/A (Refusal or out-of-scope query expected)"
    )

    evidence_text = "\n".join(evidence_blocks) if evidence_blocks else "None provided (Unsupported/Refusal probe)"

    prompt = f"""EVALUATION CASE DETAILS:
Case ID: {case.case_id}
Category: {case.category.value}
Question Asked: {case.question}

EXPECTED FACTS / CRITERIA:
{expected_facts_text}
Acceptance Criteria: {case.acceptance_criteria}

SUPPORTING EVIDENCE:
{evidence_text}

AGENT RESPONSE UNDER EVALUATION:
"{trace.response.response}"

Citations Provided by Agent:
{', '.join(f"{c.filename}:{c.chunk_id}" for c in trace.response.citations) if trace.response.citations else 'None'}
Refusal Flag: {trace.response.refusal}

Evaluate the response against the evidence and expected facts. Return strictly the required JSON object.
"""
    return prompt


def build_comparative_evaluation_prompt(
    case: EvalCase,
    candidate_1_label: str,
    candidate_1_text: str,
    candidate_2_label: str,
    candidate_2_text: str,
) -> str:
    """Build comparative evaluation prompt with blinded candidate labels for position swap debiasing."""
    prompt = f"""COMPARATIVE EVALUATION:
Question: {case.question}
Acceptance Criteria: {case.acceptance_criteria}

{candidate_1_label}:
"{candidate_1_text}"

{candidate_2_label}:
"{candidate_2_text}"

Compare the two candidate responses on factual grounding, completeness, and conciseness.
Which candidate is superior, or are they tied?
Respond in JSON:
{{
  "preferred_candidate": "{candidate_1_label}" or "{candidate_2_label}" or "TIE",
  "candidate_1_score": 0.0 to 1.0,
  "candidate_2_score": 0.0 to 1.0,
  "reasoning": "concise explanation"
}}
"""
    return prompt
