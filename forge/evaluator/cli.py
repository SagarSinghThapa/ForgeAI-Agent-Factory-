"""Command line interface for executing evaluation suites against generated agents."""

import argparse
import asyncio
from pathlib import Path
import sys

from forge.evaluator.harness import EvaluationHarness
from forge.evaluator.models import EvalDataset
from forge.generator.models import AgentDefinition
from forge.judge.hybrid import HybridJudge
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool
from forge.tools.registry.weather import PublicWeatherAPITool


def parse_args():
    parser = argparse.ArgumentParser(description="ForgeAI Evaluation Suite Runner")
    parser.add_argument("--dataset", required=True, help="Path to evaluation dataset JSON file")
    parser.add_argument("--agent", required=True, help="Path to agent definition JSON file")
    parser.add_argument("--held-out", action="store_true", help="Run against held-out test partition only")
    parser.add_argument("--output", help="Optional path to save evaluation run results JSON")
    return parser.parse_args()


async def main():
    args = parse_args()
    dataset_path = Path(args.dataset)
    agent_path = Path(args.agent)

    if not dataset_path.exists():
        print(f"Error: Dataset file not found at {dataset_path}", file=sys.stderr)
        sys.exit(1)
    if not agent_path.exists():
        print(f"Error: Agent definition file not found at {agent_path}", file=sys.stderr)
        sys.exit(1)

    print(f"Loading dataset: {dataset_path.name}")
    dataset = EvalDataset.load(dataset_path)

    print(f"Loading agent: {agent_path.name}")
    agent_def = AgentDefinition.load(agent_path)

    # Initialize gateway with all registered tools
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CurrentDateTool())
    gateway.register_tool(CSVLookupTool())
    gateway.register_tool(PublicWeatherAPITool())

    # Build runner & judge
    runner = AgentRunner(agent_def=agent_def, gateway=gateway)
    judge = HybridJudge()
    allowed_tool_names = [t.tool_name for t in agent_def.tools]

    harness = EvaluationHarness(runner=runner, judge=judge, allowed_tools=allowed_tool_names)

    partition_label = "Held-Out" if args.held_out else "Optimization"
    print(f"\nExecuting {partition_label} Evaluation Suite ({len(dataset.get_held_out_cases() if args.held_out else dataset.get_optimization_cases())} cases)...")

    run_result = await harness.run_dataset(dataset, use_held_out=args.held_out)

    # Output summary scorecard
    summary = run_result.summary
    print("\n" + "=" * 60)
    print(f"EVALUATION RUN COMPLETE: {run_result.run_id}")
    print("=" * 60)
    print(f"Total Cases:        {summary.total_cases}")
    print(f"Passed Cases:       {summary.passed_cases} ({summary.pass_rate * 100:.1f}%)")
    print(f"Failed Cases:       {summary.failed_cases}")
    print(f"Errors:             {summary.error_cases}")
    print(f"Inconclusive:       {summary.inconclusive_cases}")
    print(f"Unverified:         {summary.unverified_cases}")
    print(f"Average Latency:    {summary.average_latency_ms:.1f} ms")
    print("-" * 60)
    print("Category Breakdown:")
    for cat, score in summary.category_scores.items():
        print(f"  - {cat:<24} : {score * 100:.1f}%")
    print("=" * 60)

    # Save output if requested
    out_path = Path(args.output) if args.output else Path(f"artifacts/runs/{run_result.run_id}.json")
    saved_file = run_result.save(out_path)
    print(f"\nRun result persisted to: {saved_file}")


if __name__ == "__main__":
    asyncio.run(main())
