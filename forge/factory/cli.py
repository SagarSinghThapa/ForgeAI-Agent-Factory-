"""Command-line interface for running the ForgeAI autonomous Agent Factory."""

import argparse
import asyncio
from pathlib import Path
import sys

from forge.factory.models import FactoryConfig
from forge.factory.orchestrator import AgentFactoryOrchestrator


def parse_args():
    parser = argparse.ArgumentParser(description="ForgeAI Autonomous Agent Factory CLI")
    parser.add_argument("--brief", type=str, required=True, help="1-paragraph business brief string or path to BRIEF.md")
    parser.add_argument("--docs", type=Path, required=True, help="Directory containing source documents")
    parser.add_argument("--output", type=Path, required=True, help="Output directory for generated artifacts")
    parser.add_argument("--provider", type=str, default="ollama", help="LLM provider (default: ollama)")
    parser.add_argument("--model", type=str, default="llama3.2:3b", help="Model name (default: llama3.2:3b)")
    parser.add_argument("--iterations", type=int, default=3, help="Max optimization iterations (default: 3)")
    parser.add_argument("--min-cases", type=int, default=20, help="Minimum evaluation cases (default: 20)")
    parser.add_argument("--resume", action="store_true", help="Resume pipeline from latest checkpoint")
    parser.add_argument("--interactive", action="store_true", help="Enable interactive clarification dialogue")
    return parser.parse_args()


async def async_main():
    args = parse_args()

    brief_text = args.brief
    brief_path = Path(args.brief)
    if brief_path.exists() and brief_path.is_file():
        brief_text = brief_path.read_text(encoding="utf-8")

    config = FactoryConfig(
        brief=brief_text,
        documents_dir=args.docs,
        output_dir=args.output,
        model_provider=args.provider,
        model_name=args.model,
        max_iterations=args.iterations,
        unattended=not args.interactive,
        min_eval_cases=args.min_cases,
    )

    orchestrator = AgentFactoryOrchestrator(config=config)
    print("=" * 70)
    print("FORGEAI — AUTONOMOUS AGENT FACTORY")
    print("=" * 70)
    print(f"Output Directory: {config.output_dir}")
    print(f"Mode: {'Unattended (Headless)' if config.unattended else 'Interactive'}")
    print(f"Model Provider: {config.model_provider} ({config.model_name})")
    print(f"Optimization Budget: <= {config.max_iterations} iterations")
    print("-" * 70)

    if args.resume:
        print("Resuming execution from existing stage checkpoints...")
        manifest = await orchestrator.resume()
    else:
        print("Starting full autonomous pipeline execution...")
        manifest = await orchestrator.run()

    print("=" * 70)
    print("FACTORY EXECUTION COMPLETED")
    print("=" * 70)
    print(f"Run ID: {manifest.run_id}")
    print(f"Total Duration: {manifest.total_duration_ms / 1000:.2f}s")
    print(f"Initial Version: {manifest.initial_version} -> Final: {manifest.final_version}")
    print(f"Baseline Pass Rate: {manifest.baseline_pass_rate:.1%}")
    print(f"Final Dev Pass Rate: {manifest.final_dev_pass_rate:.1%}")
    if manifest.held_out_pass_rate is not None:
        print(f"Held-Out Pass Rate: {manifest.held_out_pass_rate:.1%}")
    print(f"Readiness Verdict: {manifest.readiness_verdict}")
    print(f"Total Artifacts Packaged: {len(manifest.artifacts)}")
    print(f"Artifact Manifest: {config.output_dir / 'manifest.json'}")
    print(f"Quality Report: {config.output_dir / 'quality_report.md'}")
    print(f"Runnable Agent Bundle: {config.output_dir / 'runnable_agent'}")


def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
