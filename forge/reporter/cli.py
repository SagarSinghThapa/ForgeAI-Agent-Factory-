"""Command-line interface for generating honest quality reports from saved evaluation checkpoints."""

import argparse
import json
from pathlib import Path
import sys
from forge.optimizer.loop import IterationCheckpoint, OptimizationResult
from forge.reporter.reporter import HonestReporter


def main():
    parser = argparse.ArgumentParser(description="ForgeAI Honest Quality Reporter CLI")
    parser.add_argument(
        "--checkpoint-dir",
        type=Path,
        default=Path("artifacts/checkpoints"),
        help="Path to directory containing iteration checkpoints",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/reports"),
        help="Path to output report directory",
    )
    parser.add_argument(
        "--agent-id",
        type=str,
        required=True,
        help="Agent ID to generate report for",
    )
    args = parser.parse_args()

    checkpoint_files = sorted(args.checkpoint_dir.glob(f"{args.agent_id}_iter_*.json"))
    if not checkpoint_files:
        print(f"Error: No checkpoints found for agent '{args.agent_id}' in {args.checkpoint_dir}", file=sys.stderr)
        sys.exit(1)

    checkpoints = [IterationCheckpoint.load(f) for f in checkpoint_files]
    init_agent = checkpoints[0].agent_definition
    best_cp = max(checkpoints, key=lambda cp: cp.eval_summary.pass_rate)

    accepted_patches = [cp.patch_applied for cp in checkpoints if cp.patch_applied and cp.status.value == "accepted"]
    rejected_patches = [cp.patch_applied for cp in checkpoints if cp.patch_applied and cp.status.value == "rejected"]

    opt_result = OptimizationResult(
        initial_agent=init_agent,
        best_agent=best_cp.agent_definition,
        baseline_pass_rate=checkpoints[0].eval_summary.pass_rate,
        best_pass_rate=best_cp.eval_summary.pass_rate,
        iterations_completed=len([c for c in checkpoints if c.iteration_index > 0]),
        history=checkpoints,
        accepted_patches=accepted_patches,
        rejected_patches=rejected_patches,
        stopping_reason="CLI_EXPORT",
    )

    reporter = HonestReporter(output_dir=args.output_dir)
    report = reporter.generate_report(opt_result)
    json_path, md_path = reporter.save_report(report)

    print(f"Generated Quality Report successfully:")
    print(f"  JSON: {json_path}")
    print(f"  Markdown: {md_path}")
    print(f"  Readiness: {report.readiness_verdict.value}")
    print(f"  Baseline Pass Rate: {report.baseline_pass_rate:.1%}")
    print(f"  Final Pass Rate: {report.final_dev_pass_rate:.1%}")


if __name__ == "__main__":
    main()
