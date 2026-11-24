"""Demonstration runner for generating complete OceanAI Demonstration Packages A and B."""

import asyncio
from pathlib import Path
import time
from typing import Optional

from forge.core.logging import get_logger
from forge.factory.models import FactoryConfig, FactoryRunManifest
from forge.factory.orchestrator import AgentFactoryOrchestrator

logger = get_logger("forge.factory.runner_demo")


async def run_demonstration_a(
    root_dir: Optional[Path] = None,
    max_iterations: int = 2,
    min_eval_cases: int = 20,
) -> FactoryRunManifest:
    """Execute Demonstration A: HR Policy Assistant."""
    base = root_dir or Path.cwd()
    brief_file = base / "demonstrations" / "hr_policy" / "BRIEF.md"
    docs_dir = base / "demonstrations" / "hr_policy" / "docs"
    out_dir = base / "artifacts" / "demonstrations" / "demo_a_hr_policy"

    brief_text = brief_file.read_text(encoding="utf-8")
    config = FactoryConfig(
        brief=brief_text,
        documents_dir=docs_dir,
        output_dir=out_dir,
        max_iterations=max_iterations,
        unattended=True,
        min_eval_cases=min_eval_cases,
    )

    logger.info("Executing Demonstration A (HR Policy Assistant)...")
    orchestrator = AgentFactoryOrchestrator(config=config, run_id="demo_a_hr_policy")
    manifest = await orchestrator.run()
    held_out_str = f"{manifest.held_out_pass_rate:.1%}" if manifest.held_out_pass_rate is not None else "N/A"
    logger.info(
        f"Demonstration A completed with status: {manifest.status}, "
        f"dev pass: {manifest.final_dev_pass_rate:.1%}, "
        f"held-out pass: {held_out_str}"
    )
    return manifest


async def run_demonstration_b(
    root_dir: Optional[Path] = None,
    max_iterations: int = 2,
    min_eval_cases: int = 20,
) -> FactoryRunManifest:
    """Execute Demonstration B: Maritime Spares Procurement Assistant."""
    base = root_dir or Path.cwd()
    brief_file = base / "demonstrations" / "maritime_spares" / "BRIEF.md"
    docs_dir = base / "demonstrations" / "maritime_spares" / "docs"
    out_dir = base / "artifacts" / "demonstrations" / "demo_b_maritime_spares"

    brief_text = brief_file.read_text(encoding="utf-8")
    config = FactoryConfig(
        brief=brief_text,
        documents_dir=docs_dir,
        output_dir=out_dir,
        max_iterations=max_iterations,
        unattended=True,
        min_eval_cases=min_eval_cases,
    )

    logger.info("Executing Demonstration B (Maritime Spares Procurement Assistant)...")
    orchestrator = AgentFactoryOrchestrator(config=config, run_id="demo_b_maritime_spares")
    manifest = await orchestrator.run()
    held_out_str = f"{manifest.held_out_pass_rate:.1%}" if manifest.held_out_pass_rate is not None else "N/A"
    logger.info(
        f"Demonstration B completed with status: {manifest.status}, "
        f"dev pass: {manifest.final_dev_pass_rate:.1%}, "
        f"held-out pass: {held_out_str}"
    )
    return manifest


async def main():
    start = time.perf_counter()
    print("=" * 75)
    print("FORGEAI — RUNNING OCEANAI DEMONSTRATION PACKAGES")
    print("=" * 75)

    print("\n--- Running Demonstration A: HR Policy Assistant ---")
    manifest_a = await run_demonstration_a()
    print(f"Demo A Done: {manifest_a.status} (Artifacts: {len(manifest_a.artifacts)})")

    print("\n--- Running Demonstration B: Maritime Spares Procurement Assistant ---")
    manifest_b = await run_demonstration_b()
    print(f"Demo B Done: {manifest_b.status} (Artifacts: {len(manifest_b.artifacts)})")

    total_s = time.perf_counter() - start
    print("=" * 75)
    print(f"ALL DEMONSTRATIONS SUCCESSFULLY GENERATED IN {total_s:.2f}s")
    print("=" * 75)


if __name__ == "__main__":
    asyncio.run(main())
