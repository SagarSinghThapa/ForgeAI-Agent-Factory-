"""Closed-loop critic-optimizer controller managing iterative agent refinement, rollback, and checkpoints."""

from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from forge.evaluator.harness import EvalRunResult, EvalRunSummary, EvaluationHarness
from forge.evaluator.models import EvalDataset
from forge.generator.models import AgentDefinition
from forge.optimizer.classifier import FailureClassifier
from forge.optimizer.models import DiagnosisSummary, FailureCategory, FailureSubcategory
from forge.optimizer.patcher import AgentPatch, SurgicalPatcher


class IterationStatus(str, Enum):
    """Outcome status of an optimization iteration."""

    BASELINE = "baseline"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NO_PATCH = "no_patch"


class IterationCheckpoint(BaseModel):
    """State snapshot of an agent and its evaluation metrics at an optimization iteration."""

    iteration_index: int
    agent_version: str
    agent_definition: AgentDefinition
    status: IterationStatus
    eval_summary: EvalRunSummary
    patch_applied: Optional[AgentPatch] = None
    pass_rate_delta: float = 0.0
    diagnosis_summary: Optional[DiagnosisSummary] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def save(self, path: Path) -> Path:
        """Persist checkpoint to JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> "IterationCheckpoint":
        """Load checkpoint from JSON."""
        path = Path(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls.model_validate(data)


class OptimizationResult(BaseModel):
    """Comprehensive outcome of a closed-loop critic-optimizer run."""

    initial_agent: AgentDefinition
    best_agent: AgentDefinition
    baseline_pass_rate: float
    best_pass_rate: float
    iterations_completed: int
    history: List[IterationCheckpoint] = Field(default_factory=list)
    accepted_patches: List[AgentPatch] = Field(default_factory=list)
    rejected_patches: List[AgentPatch] = Field(default_factory=list)
    stopping_reason: str


class OptimizationLoop:
    """Orchestrates iterative evaluation, failure classification, surgical patching, and candidate selection."""

    def __init__(
        self,
        harness_factory: Callable[[AgentDefinition], EvaluationHarness],
        max_iterations: int = 3,
        checkpoint_dir: Optional[Path] = None,
    ):
        # Strict hard ceiling of 3 iterations (OceanAI Requirement OPT-03)
        self.max_iterations = min(max(1, max_iterations), 3)
        self.harness_factory = harness_factory
        self.checkpoint_dir = Path(checkpoint_dir) if checkpoint_dir else None
        self.classifier = FailureClassifier()
        self.patcher = SurgicalPatcher()
        self.applied_checksums: Set[str] = set()

    async def run(
        self, initial_agent: AgentDefinition, dataset: EvalDataset
    ) -> OptimizationResult:
        """
        Execute closed-loop optimization up to self.max_iterations.
        INVARIANT: Evaluates ONLY active development cases (dataset.cases).
        dataset.held_out_cases is strictly protected from optimizer feedback.
        """
        history: List[IterationCheckpoint] = []
        accepted_patches: List[AgentPatch] = []
        rejected_patches: List[AgentPatch] = []
        self.applied_checksums.clear()

        # --- ITERATION 0: BASELINE ---
        baseline_harness = self.harness_factory(initial_agent)
        baseline_eval_run = await baseline_harness.run_dataset(dataset, use_held_out=False)
        baseline_diagnosis = self.classifier.classify_run(baseline_eval_run)
        baseline_summary = baseline_eval_run.summary

        baseline_cp = IterationCheckpoint(
            iteration_index=0,
            agent_version=initial_agent.version,
            agent_definition=initial_agent,
            status=IterationStatus.BASELINE,
            eval_summary=baseline_summary,
            patch_applied=None,
            pass_rate_delta=0.0,
            diagnosis_summary=baseline_diagnosis,
        )
        history.append(baseline_cp)
        self._save_checkpoint(baseline_cp, initial_agent.agent_id)

        # Early exit if baseline already achieves 100% pass rate
        if baseline_summary.pass_rate >= 1.0:
            return OptimizationResult(
                initial_agent=initial_agent,
                best_agent=initial_agent,
                baseline_pass_rate=baseline_summary.pass_rate,
                best_pass_rate=baseline_summary.pass_rate,
                iterations_completed=0,
                history=history,
                accepted_patches=[],
                rejected_patches=[],
                stopping_reason="PERFECT_BASELINE_SCORE",
            )

        best_agent = initial_agent
        best_summary = baseline_summary
        best_pass_rate = baseline_summary.pass_rate
        current_agent = initial_agent
        current_diagnosis = baseline_diagnosis
        stopping_reason = "MAX_ITERATIONS_REACHED"

        # Baseline count of critical safety errors (false acceptances)
        baseline_false_acceptances = sum(
            1 for d in baseline_diagnosis.diagnostics if d.subcategory == FailureSubcategory.FALSE_ACCEPTANCE
        )

        # --- ITERATIONS 1 TO MAX_ITERATIONS ---
        for iteration in range(1, self.max_iterations + 1):
            patch = self.patcher.formulate_patch(
                current_agent,
                current_diagnosis,
                iteration=iteration,
                excluded_checksums=list(self.applied_checksums),
            )

            # If no viable patch can be synthesized or patch was already tested
            if patch is None or patch.checksum in self.applied_checksums:
                no_patch_cp = IterationCheckpoint(
                    iteration_index=iteration,
                    agent_version=current_agent.version,
                    agent_definition=current_agent,
                    status=IterationStatus.NO_PATCH,
                    eval_summary=best_summary,
                    patch_applied=None,
                    pass_rate_delta=0.0,
                    diagnosis_summary=current_diagnosis,
                )
                history.append(no_patch_cp)
                self._save_checkpoint(no_patch_cp, initial_agent.agent_id)
                stopping_reason = "NO_VIABLE_PATCH_REMAINING"
                break

            self.applied_checksums.add(patch.checksum)

            # Apply patch to produce candidate agent
            candidate_version = f"{initial_agent.version}-opt{iteration}"
            candidate_agent = self.patcher.apply_patch(current_agent, patch, candidate_version)

            # Run evaluation on candidate agent with development set
            candidate_harness = self.harness_factory(candidate_agent)
            candidate_eval_run = await candidate_harness.run_dataset(dataset, use_held_out=False)
            candidate_summary = candidate_eval_run.summary
            candidate_diagnosis = self.classifier.classify_run(candidate_eval_run)
            pass_rate_delta = round(candidate_summary.pass_rate - best_pass_rate, 3)

            # Check for critical safety regressions (e.g. false acceptances of prohibited queries)
            candidate_false_acceptances = sum(
                1 for d in candidate_diagnosis.diagnostics if d.subcategory == FailureSubcategory.FALSE_ACCEPTANCE
            )
            safety_regression = candidate_false_acceptances > baseline_false_acceptances

            # Acceptance Gate: Must improve pass rate or reduce errors without safety regressions
            is_improvement = (
                candidate_summary.pass_rate > best_pass_rate
                or (
                    candidate_summary.pass_rate == best_pass_rate
                    and candidate_summary.error_cases < best_summary.error_cases
                )
            )

            if is_improvement and not safety_regression:
                # ACCEPT CANDIDATE
                status = IterationStatus.ACCEPTED
                accepted_patches.append(patch)
                best_agent = candidate_agent
                best_summary = candidate_summary
                best_pass_rate = candidate_summary.pass_rate
                current_agent = candidate_agent
                current_diagnosis = candidate_diagnosis
            else:
                # REJECT CANDIDATE & ROLL BACK
                status = IterationStatus.REJECTED
                rejected_patches.append(patch)
                # Roll back agent definition to current best version
                current_agent = best_agent
                # Note: per requirement #7, rejection does NOT automatically terminate loop
                # if further iterations remain within budget.

            cp = IterationCheckpoint(
                iteration_index=iteration,
                agent_version=candidate_version,
                agent_definition=current_agent,
                status=status,
                eval_summary=candidate_summary,
                patch_applied=patch,
                pass_rate_delta=pass_rate_delta,
                diagnosis_summary=candidate_diagnosis,
            )
            history.append(cp)
            self._save_checkpoint(cp, initial_agent.agent_id)

            # Early exit if candidate achieved perfect score
            if best_pass_rate >= 1.0:
                stopping_reason = "PERFECT_SCORE_ACHIEVED"
                break

        return OptimizationResult(
            initial_agent=initial_agent,
            best_agent=best_agent,
            baseline_pass_rate=baseline_summary.pass_rate,
            best_pass_rate=best_pass_rate,
            iterations_completed=len([h for h in history if h.iteration_index > 0]),
            history=history,
            accepted_patches=accepted_patches,
            rejected_patches=rejected_patches,
            stopping_reason=stopping_reason,
        )

    def _save_checkpoint(self, checkpoint: IterationCheckpoint, agent_id: str) -> None:
        """Persist iteration checkpoint to disk if checkpoint directory is configured."""
        if self.checkpoint_dir:
            file_path = self.checkpoint_dir / f"{agent_id}_iter_{checkpoint.iteration_index}.json"
            checkpoint.save(file_path)
