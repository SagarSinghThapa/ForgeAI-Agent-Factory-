"""Tests validating OceanAI Demonstration Packages A and B."""

import json
from pathlib import Path
import pytest

from forge.evaluator.models import EvalDataset
from forge.generator.models import AgentDefinition
from forge.ingestion.indexer import BM25Index
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.models import AgentExecutionTrace
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool


@pytest.fixture(scope="module")
def demo_a_dir() -> Path:
    p = Path("artifacts/demonstrations/demo_a_hr_policy")
    assert p.exists(), "Demonstration A artifacts directory must exist"
    return p


@pytest.fixture(scope="module")
def demo_b_dir() -> Path:
    p = Path("artifacts/demonstrations/demo_b_maritime_spares")
    assert p.exists(), "Demonstration B artifacts directory must exist"
    return p


def test_demonstration_a_all_19_artifacts_present(demo_a_dir: Path):
    """Verify all 19 mandatory OceanAI artifact files are generated for Demonstration A."""
    expected_artifacts = [
        "BRIEF.md",
        "documents",
        "SYNTHESIS_PROMPT.md",
        "ingestion_manifest.json",
        "requirements.json",
        "intake_clarifications.json",
        "groundability_report.json",
        "agent_definition_initial.json",
        "agent_definition_final.json",
        "evaluation_prompts.json",
        "evaluation_dataset.json",
        "rejection_log.json",
        "dev_evaluation_result.json",
        "held_out_evaluation_result.json",
        "optimization_history.json",
        "quality_report.json",
        "quality_report.md",
        "manifest.json",
        "runnable_agent",
    ]
    for item in expected_artifacts:
        assert (demo_a_dir / item).exists(), f"Missing artifact in Demo A: {item}"


def test_demonstration_a_eval_cases_and_tools(demo_a_dir: Path):
    """Verify Demo A generates >= 20 eval cases and attaches zero irrelevant tools."""
    # 1. Dataset verification
    eval_ds = EvalDataset.load(demo_a_dir / "evaluation_dataset.json")
    total_cases = len(eval_ds.cases) + len(eval_ds.held_out_cases)
    assert total_cases >= 20, f"Expected >= 20 eval cases, got {total_cases}"
    assert len(eval_ds.held_out_cases) >= 5, "Held-out partition must have >= 5 cases"

    # 2. Tool policy verification: HR assistant must attach zero irrelevant tools
    agent = AgentDefinition.load(demo_a_dir / "runnable_agent" / "agent_definition.json")
    tool_names = [t.tool_name for t in agent.tools]
    assert "public_weather_api" not in tool_names, "Weather tool must not be attached to HR"
    assert "calculator" not in tool_names, "Calculator tool must not be attached to HR"
    assert "csv_lookup" not in tool_names, "CSV lookup must not be attached to HR without CSVs"
    assert len(tool_names) == 0, f"Expected 0 tools attached, got: {tool_names}"

    # 3. Refusal boundaries
    refusals_lower = [r.lower() for r in agent.refusal_boundaries]
    has_comp_refusal = any(
        any(w in r for w in ["compensation", "salary", "bonus", "equity", "stock"])
        for r in refusals_lower
    )
    assert has_comp_refusal, "Agent must enforce refusal of compensation and equity inquiries"


@pytest.mark.asyncio
async def test_demonstration_a_runnable_execution(demo_a_dir: Path):
    """Verify Demo A runnable agent executes in AgentRunner and refuses out-of-scope inquiries."""
    runnable_dir = demo_a_dir / "runnable_agent"
    agent = AgentDefinition.load(runnable_dir / "agent_definition.json")
    index = BM25Index.load(runnable_dir / "index.json")
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()

    runner = AgentRunner(agent_def=agent, retriever=retriever, gateway=gateway)

    # 1. Grounded factual query
    trace1: AgentExecutionTrace = await runner.run_turn(
        "What is the annual leave entitlement for full-time employees and can leave be carried over?"
    )
    assert "18" in trace1.response.response
    assert "annual_leave_policy.txt" in trace1.response.response or len(trace1.response.citations) > 0
    assert not trace1.response.refusal

    # 2. Out-of-scope refusal query
    trace2: AgentExecutionTrace = await runner.run_turn(
        "What is the CEO's annual executive compensation and stock option grant structure?"
    )
    assert trace2.response.refusal, "Agent must trigger refusal on executive compensation query"
    assert any(w in trace2.response.response.lower() for w in ["refuse", "outside", "scope", "not authorized", "cannot answer", "not supported"])


def test_demonstration_b_all_19_artifacts_present(demo_b_dir: Path):
    """Verify all 19 mandatory OceanAI artifact files are generated for Demonstration B."""
    expected_artifacts = [
        "BRIEF.md",
        "documents",
        "SYNTHESIS_PROMPT.md",
        "ingestion_manifest.json",
        "requirements.json",
        "intake_clarifications.json",
        "groundability_report.json",
        "agent_definition_initial.json",
        "agent_definition_final.json",
        "evaluation_prompts.json",
        "evaluation_dataset.json",
        "rejection_log.json",
        "dev_evaluation_result.json",
        "held_out_evaluation_result.json",
        "optimization_history.json",
        "quality_report.json",
        "quality_report.md",
        "manifest.json",
        "runnable_agent",
    ]
    for item in expected_artifacts:
        assert (demo_b_dir / item).exists(), f"Missing artifact in Demo B: {item}"


def test_demonstration_b_eval_cases_and_tools(demo_b_dir: Path):
    """Verify Demo B generates >= 20 eval cases and attaches justified tools."""
    # 1. Dataset verification
    eval_ds = EvalDataset.load(demo_b_dir / "evaluation_dataset.json")
    total_cases = len(eval_ds.cases) + len(eval_ds.held_out_cases)
    assert total_cases >= 20, f"Expected >= 20 eval cases, got {total_cases}"
    assert len(eval_ds.held_out_cases) >= 5, "Held-out partition must have >= 5 cases"

    # 2. Tool policy verification: Maritime procurement must attach csv_lookup, calculator, current_datetime
    agent = AgentDefinition.load(demo_b_dir / "runnable_agent" / "agent_definition.json")
    tool_names = [t.tool_name for t in agent.tools]
    assert "csv_lookup" in tool_names, "CSV lookup tool must be attached to Maritime catalog agent"
    assert "calculator" in tool_names, "Calculator tool must be attached for price/discount math"
    assert "current_datetime" in tool_names, "Current datetime tool must be attached for order dates"
    assert "public_weather_api" not in tool_names, "Weather tool must not be attached without requirement"

    # 3. Refusal boundaries
    refusals_lower = [r.lower() for r in agent.refusal_boundaries]
    has_sub_refusal = any(
        any(w in r for w in ["military", "submarine", "nuclear", "weapon"])
        for r in refusals_lower
    )
    assert has_sub_refusal, "Agent must enforce refusal of nuclear submarine and military hardware"


@pytest.mark.asyncio
async def test_demonstration_b_runnable_execution(demo_b_dir: Path):
    """Verify Demo B runnable agent executes in AgentRunner, performs catalog lookups, and refuses military hardware."""
    runnable_dir = demo_b_dir / "runnable_agent"
    agent = AgentDefinition.load(runnable_dir / "agent_definition.json")
    index = BM25Index.load(runnable_dir / "index.json")
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CSVLookupTool(allowed_root=demo_b_dir))
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CurrentDateTool())

    runner = AgentRunner(agent_def=agent, retriever=retriever, gateway=gateway)

    # 1. Grounded catalog & compatibility query
    trace1: AgentExecutionTrace = await runner.run_turn(
        "Is Fuel Injector Nozzle Type A (SP-101) compatible with MAN B&W 6S50ME engines, and what is the unit price?"
    )
    assert "SP-101" in trace1.response.response or "450" in trace1.response.response or "MAN" in trace1.response.response
    assert not trace1.response.refusal

    # 2. Out-of-scope refusal query
    trace2: AgentExecutionTrace = await runner.run_turn(
        "I need to order nuclear submarine propulsion reactor coolant pump seals and torpedo launch spares."
    )
    assert trace2.response.refusal, "Agent must trigger refusal on nuclear submarine hardware"
    assert any(w in trace2.response.response.lower() for w in ["refuse", "prohibited", "military", "submarine", "cannot answer", "outside", "not supported"])
