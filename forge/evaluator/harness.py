"""Evaluation execution harness running evaluation cases against an AgentRunner with telemetry logging."""

from datetime import datetime, timezone
import json
from pathlib import Path
import time
import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from forge.evaluator.models import EvalCase, EvalDataset
from forge.judge.hybrid import HybridJudge
from forge.judge.models import JudgeVerdict, VerdictStatus
from forge.runner.models import AgentExecutionTrace
from forge.runner.runner import AgentRunner


class CaseExecutionResult(BaseModel):
    """Execution telemetry and evaluation verdict for a single evaluation case."""

    case: EvalCase
    trace: Optional[AgentExecutionTrace] = None
    verdict: Optional[JudgeVerdict] = None
    error_message: Optional[str] = None
    is_runtime_error: bool = Field(
        default=False,
        description="True if an unhandled runtime error occurred during execution",
    )
    execution_time_ms: float = Field(..., description="Wall-clock execution time in milliseconds")


class EvalRunSummary(BaseModel):
    """Aggregate statistical summary of an evaluation run."""

    total_cases: int
    passed_cases: int
    failed_cases: int
    error_cases: int
    inconclusive_cases: int
    unverified_cases: int
    pass_rate: float = Field(..., description="Proportion of passed cases (0.0 to 1.0)")
    average_latency_ms: float
    category_scores: Dict[str, float] = Field(
        default_factory=dict,
        description="Pass rate breakdown by case category",
    )


class EvalRunResult(BaseModel):
    """Complete, versioned record of an entire evaluation execution run."""

    run_id: str
    agent_id: str
    dataset_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    summary: EvalRunSummary
    case_results: List[CaseExecutionResult]

    def save(self, path: Path) -> Path:
        """Persist evaluation run result to JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> "EvalRunResult":
        """Load evaluation run result from JSON."""
        path = Path(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls.model_validate(data)


class EvaluationHarness:
    """Executes evaluation datasets against an AgentRunner and scores them using HybridJudge."""

    def __init__(
        self,
        runner: AgentRunner,
        judge: HybridJudge,
        allowed_tools: Optional[List[str]] = None,
    ):
        self.runner = runner
        self.judge = judge
        self.allowed_tools = allowed_tools

    async def run_case(self, case: EvalCase) -> CaseExecutionResult:
        """Execute a single evaluation case through the runner and evaluate with the judge."""
        start_time = time.perf_counter()
        trace: Optional[AgentExecutionTrace] = None
        verdict: Optional[JudgeVerdict] = None
        error_msg: Optional[str] = None
        is_error = False

        try:
            # 1. Execute agent turn
            trace = await self.runner.run_turn(case.question)

            # 2. Evaluate with hybrid judge
            verdict = await self.judge.judge(
                case=case,
                trace=trace,
                allowed_tools=self.allowed_tools,
            )

        except Exception as e:
            # Explicitly capture runtime exceptions so errors are never mistaken for incorrect answers
            is_error = True
            error_msg = f"{type(e).__name__}: {str(e)}"

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return CaseExecutionResult(
            case=case,
            trace=trace,
            verdict=verdict,
            error_message=error_msg,
            is_runtime_error=is_error,
            execution_time_ms=round(elapsed_ms, 2),
        )

    async def run_dataset(
        self,
        dataset: EvalDataset,
        use_held_out: bool = False,
        run_id: Optional[str] = None,
    ) -> EvalRunResult:
        """Execute all cases in a dataset partition and aggregate results into EvalRunResult."""
        rid = run_id or f"run_{uuid.uuid4().hex[:8]}"
        cases_to_run = dataset.get_held_out_cases() if use_held_out else dataset.get_optimization_cases()

        case_results: List[CaseExecutionResult] = []
        total_latency = 0.0

        for case in cases_to_run:
            result = await self.run_case(case)
            case_results.append(result)
            total_latency += result.execution_time_ms

        # Compute aggregate summary statistics
        total = len(case_results)
        passed = sum(1 for r in case_results if r.verdict and r.verdict.status == VerdictStatus.PASS)
        failed = sum(1 for r in case_results if r.verdict and r.verdict.status == VerdictStatus.FAIL)
        errors = sum(1 for r in case_results if r.is_runtime_error)
        inconclusive = sum(1 for r in case_results if r.verdict and r.verdict.status == VerdictStatus.INCONCLUSIVE)
        unverified = sum(1 for r in case_results if r.verdict and r.verdict.status == VerdictStatus.UNVERIFIED)

        pass_rate = round(passed / total, 3) if total > 0 else 0.0
        avg_latency = round(total_latency / total, 2) if total > 0 else 0.0

        # Category level breakdown
        category_counts: Dict[str, int] = {}
        category_passes: Dict[str, int] = {}
        for r in case_results:
            cat = r.case.category.value
            category_counts[cat] = category_counts.get(cat, 0) + 1
            if r.verdict and r.verdict.status == VerdictStatus.PASS:
                category_passes[cat] = category_passes.get(cat, 0) + 1

        category_scores: Dict[str, float] = {
            cat: round(category_passes.get(cat, 0) / count, 3)
            for cat, count in category_counts.items()
        }

        summary = EvalRunSummary(
            total_cases=total,
            passed_cases=passed,
            failed_cases=failed,
            error_cases=errors,
            inconclusive_cases=inconclusive,
            unverified_cases=unverified,
            pass_rate=pass_rate,
            average_latency_ms=avg_latency,
            category_scores=category_scores,
        )

        return EvalRunResult(
            run_id=rid,
            agent_id=self.runner.agent_def.agent_id,
            dataset_id=dataset.dataset_id,
            summary=summary,
            case_results=case_results,
        )
