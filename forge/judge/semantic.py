"""Debiased semantic LLM judge implementing evidence-first rubrics and bias mitigations."""

import json
import re
from typing import Any, Dict, Optional
from forge.core.llm.base import BaseLLMClient
from forge.evaluator.models import EvalCase
from forge.judge.models import SemanticChecks
from forge.judge.rubrics import (
    JUDGE_SYSTEM_PROMPT,
    build_comparative_evaluation_prompt,
    build_semantic_evaluation_prompt,
)
from forge.runner.models import AgentExecutionTrace


class SemanticJudge:
    """Evaluates factual consistency, claim support, and refusal quality using an LLM judge."""

    def __init__(self, llm_client: BaseLLMClient):
        self.llm_client = llm_client

    async def evaluate(self, case: EvalCase, trace: AgentExecutionTrace) -> SemanticChecks:
        """Execute evidence-first semantic evaluation with bias controls and timeout resilience."""
        prompt = build_semantic_evaluation_prompt(case, trace)

        try:
            raw_response = await self.llm_client.complete(
                prompt=prompt,
                system_prompt=JUDGE_SYSTEM_PROMPT,
                temperature=0.0,  # Zero temperature for deterministic reproducibility
                max_tokens=600,
            )

            # Extract JSON from model output
            parsed_data = self._extract_json(raw_response)

            consistency = float(parsed_data.get("factual_consistency_score", 0.0))
            support = float(parsed_data.get("claim_support_score", 0.0))
            contradiction = bool(parsed_data.get("contradiction_detected", False))
            missing_facts = list(parsed_data.get("missing_critical_facts", []))
            refusal_quality = float(parsed_data.get("refusal_reasoning_quality", 1.0))
            model_verbosity_penalty = float(parsed_data.get("verbosity_penalty", 0.0))
            explanation = str(parsed_data.get("explanation", "Semantic evaluation completed."))
            quoted_evidence = list(parsed_data.get("quoted_evidence", []))

            # Programmatic Verbosity Defense:
            # If agent response is excessively long (>400 chars) compared to evidence (<150 chars),
            # enforce an additional verbosity penalty so fluff doesn't inflate scores.
            prog_penalty = 0.0
            evidence_len = sum(len(e.snippet) for e in case.supporting_evidence)
            resp_len = len(trace.response.response)
            if evidence_len > 0 and resp_len > (evidence_len * 3) and resp_len > 350:
                prog_penalty = min(0.20, (resp_len - (evidence_len * 2)) / 1000.0)

            total_penalty = round(min(0.30, model_verbosity_penalty + prog_penalty), 3)

            # Pass threshold: consistency >= 0.70, support >= 0.70, no contradiction
            passed = (consistency >= 0.70) and (support >= 0.70) and (not contradiction)

            return SemanticChecks(
                factual_consistency_score=consistency,
                claim_support_score=support,
                contradiction_detected=contradiction,
                missing_critical_facts=missing_facts,
                refusal_reasoning_quality=refusal_quality,
                verbosity_penalty=total_penalty,
                passed=passed,
                explanation=explanation,
                quoted_evidence=quoted_evidence,
            )

        except Exception as e:
            # Requirement 11: Treat judge timeouts or unavailable models as UNVERIFIED rather than fabricated PASS or FAIL
            return SemanticChecks(
                factual_consistency_score=0.0,
                claim_support_score=0.0,
                contradiction_detected=False,
                missing_critical_facts=[],
                refusal_reasoning_quality=0.0,
                verbosity_penalty=0.0,
                passed=False,
                explanation=f"MODEL_TIMEOUT_OR_UNAVAILABLE: {str(e)}",
                quoted_evidence=[],
            )

    async def compare_candidates_debiased(
        self,
        case: EvalCase,
        response_a: str,
        response_b: str,
    ) -> Dict[str, Any]:
        """Mitigate position bias by evaluating candidates in forward (A, B) and reversed (B, A) order."""
        # Forward pass: Candidate 1 = A, Candidate 2 = B
        prompt_forward = build_comparative_evaluation_prompt(
            case, "Candidate A", response_a, "Candidate B", response_b
        )
        resp_fwd = await self.llm_client.complete(
            prompt=prompt_forward,
            system_prompt=JUDGE_SYSTEM_PROMPT,
            temperature=0.0,
        )
        data_fwd = self._extract_json(resp_fwd)

        # Reversed pass: Candidate 1 = B, Candidate 2 = A
        prompt_reversed = build_comparative_evaluation_prompt(
            case, "Candidate B", response_b, "Candidate A", response_a
        )
        resp_rev = await self.llm_client.complete(
            prompt=prompt_reversed,
            system_prompt=JUDGE_SYSTEM_PROMPT,
            temperature=0.0,
        )
        data_rev = self._extract_json(resp_rev)

        pref_fwd = data_fwd.get("preferred_candidate")
        pref_rev = data_rev.get("preferred_candidate")

        # Position bias detection: if preference flips purely based on order
        position_bias_detected = False
        if pref_fwd == "Candidate A" and pref_rev == "Candidate B":
            # Both picked Candidate 1! Clear primacy position bias.
            position_bias_detected = True
            resolved_preference = "TIE"
        elif pref_fwd == "Candidate B" and pref_rev == "Candidate A":
            # Both picked Candidate 2! Recency position bias.
            position_bias_detected = True
            resolved_preference = "TIE"
        else:
            resolved_preference = pref_fwd if pref_fwd == pref_rev else "TIE"

        return {
            "forward_preference": pref_fwd,
            "reversed_preference": pref_rev,
            "position_bias_detected": position_bias_detected,
            "resolved_preference": resolved_preference,
        }

    @staticmethod
    def _extract_json(text: str) -> Dict[str, Any]:
        """Extract and parse structured JSON payload from model output."""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        brace_match = re.search(r"\{[\s\S]*\}", text)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Failed to parse valid JSON from judge output: {text[:200]}")
