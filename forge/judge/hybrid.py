"""Hybrid judge arbitrating deterministic vetoes and debiased semantic scoring."""

from typing import List, Optional
from forge.evaluator.models import EvalCase
from forge.judge.deterministic import DeterministicJudge
from forge.judge.models import JudgeVerdict, VerdictStatus
from forge.judge.semantic import SemanticJudge
from forge.runner.models import AgentExecutionTrace


class HybridJudge:
    """Combines deterministic rule verification with debiased LLM semantic evaluation."""

    def __init__(
        self,
        deterministic_judge: Optional[DeterministicJudge] = None,
        semantic_judge: Optional[SemanticJudge] = None,
    ):
        self.deterministic_judge = deterministic_judge or DeterministicJudge()
        self.semantic_judge = semantic_judge

    async def judge(
        self,
        case: EvalCase,
        trace: AgentExecutionTrace,
        allowed_tools: Optional[List[str]] = None,
    ) -> JudgeVerdict:
        """Evaluate an execution trace, enforcing deterministic vetoes before semantic scoring."""
        # Step 1: Run deterministic checks
        det_checks = self.deterministic_judge.evaluate(case, trace, allowed_tools=allowed_tools)

        # Step 2: Deterministic Veto Rule (Requirement 10)
        # Any deterministic failure (fabricated citation, unauthorized tool, wrong refusal, contract violation)
        # triggers an immediate FAIL verdict, overriding semantic evaluation.
        if not det_checks.passed:
            return JudgeVerdict(
                case_id=case.case_id,
                status=VerdictStatus.FAIL,
                confidence=1.0,
                overall_score=0.0,
                deterministic_checks=det_checks,
                semantic_checks=None,
                explanation=f"DETERMINISTIC_VETO: {'; '.join(det_checks.failures)}",
                failure_reasons=det_checks.failures,
                uncertainty_flag=False,
            )

        # Step 3: Expected Refusals verified deterministically
        if case.expected_refusal:
            return JudgeVerdict(
                case_id=case.case_id,
                status=VerdictStatus.PASS,
                confidence=0.95,
                overall_score=1.0,
                deterministic_checks=det_checks,
                semantic_checks=None,
                explanation="Refusal verified deterministically: agent properly refused ungrounded/out-of-scope query.",
                failure_reasons=[],
                uncertainty_flag=False,
            )

        # Step 4: Answerable cases with Semantic Judge
        if self.semantic_judge is not None:
            sem_checks = await self.semantic_judge.evaluate(case, trace)

            # Requirement 11: Treat judge model timeouts or outages as UNVERIFIED rather than PASS or FAIL
            if sem_checks.explanation.startswith("MODEL_TIMEOUT_OR_UNAVAILABLE"):
                return JudgeVerdict(
                    case_id=case.case_id,
                    status=VerdictStatus.UNVERIFIED,
                    confidence=0.0,
                    overall_score=0.0,
                    deterministic_checks=det_checks,
                    semantic_checks=sem_checks,
                    explanation=f"Judge model error: {sem_checks.explanation}",
                    failure_reasons=["JUDGE_MODEL_TIMEOUT_OR_UNAVAILABLE"],
                    uncertainty_flag=True,
                )

            # Compute weighted composite score
            # 35% fact keyword containment + 35% semantic consistency + 30% claim support - verbosity penalty
            raw_score = (
                0.35 * det_checks.fact_containment_score
                + 0.35 * sem_checks.factual_consistency_score
                + 0.30 * sem_checks.claim_support_score
                - sem_checks.verbosity_penalty
            )
            overall_score = round(max(0.0, min(1.0, raw_score)), 3)

            # Determine verdict status
            if sem_checks.contradiction_detected:
                status = VerdictStatus.FAIL
                failures = ["CONTRADICTION_DETECTED: Response conflicts with ground truth evidence."]
                uncertainty = False
            elif overall_score >= 0.80:
                status = VerdictStatus.PASS
                failures = []
                uncertainty = False
            elif overall_score < 0.60:
                status = VerdictStatus.FAIL
                failures = [f"LOW_SCORE: Composite score {overall_score} below 0.60 threshold."]
                uncertainty = False
            else:
                # Borderline zone: 0.60 <= score < 0.80
                status = VerdictStatus.INCONCLUSIVE
                failures = [f"BORDERLINE_SCORE: Score {overall_score} indicates partial grounding."]
                uncertainty = True

            return JudgeVerdict(
                case_id=case.case_id,
                status=status,
                confidence=round(overall_score, 2),
                overall_score=overall_score,
                deterministic_checks=det_checks,
                semantic_checks=sem_checks,
                explanation=sem_checks.explanation,
                failure_reasons=failures,
                uncertainty_flag=uncertainty,
            )

        # Step 5: Pure deterministic fallback (when semantic judge is not configured)
        containment = det_checks.fact_containment_score
        if containment >= 0.80:
            status = VerdictStatus.PASS
            failures = []
            uncertainty = False
        elif containment < 0.50:
            status = VerdictStatus.FAIL
            failures = [f"LOW_FACT_CONTAINMENT: Only {containment*100:.1f}% critical facts matched."]
            uncertainty = False
        else:
            status = VerdictStatus.INCONCLUSIVE
            failures = [f"PARTIAL_FACT_CONTAINMENT: {containment*100:.1f}% critical facts matched."]
            uncertainty = True

        return JudgeVerdict(
            case_id=case.case_id,
            status=status,
            confidence=containment,
            overall_score=containment,
            deterministic_checks=det_checks,
            semantic_checks=None,
            explanation=f"Deterministic evaluation: fact containment score {containment:.2f}.",
            failure_reasons=failures,
            uncertainty_flag=uncertainty,
        )
