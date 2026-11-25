"""Multi-domain integration and live Ollama tests for Phase 2."""

import csv
from pathlib import Path
from typing import Tuple
import pytest

from forge.core.llm.ollama import OllamaClient
from forge.generator.generator import DeclarativeAgentGenerator
from forge.generator.models import ModelConfig
from forge.guard.checker import GroundabilityGuard
from forge.guard.models import GroundabilityStatus
from forge.ingestion.indexer import BM25Index
from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.intake.interviewer import IntakeInterviewer
from forge.intake.models import StructuredRequirements
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool


def setup_multi_domain_data(base_dir: Path) -> Tuple[Path, Path]:
    """Create test document folders for Domain A (HR) and Domain B (Maritime)."""
    hr_dir = base_dir / "hr_docs"
    hr_dir.mkdir(parents=True, exist_ok=True)
    (hr_dir / "singapore_benefits.txt").write_text(
        "Singapore Office Benefits Policy:\n"
        "1. Full-time employees are entitled to 18 days of paid annual leave per calendar year.\n"
        "2. Medical sick leave is 14 days with an official medical certificate.\n"
        "3. Overtime pay is restricted to non-exempt operational staff.",
        encoding="utf-8",
    )

    marine_dir = base_dir / "marine_docs"
    marine_dir.mkdir(parents=True, exist_ok=True)
    csv_file = marine_dir / "vessel_spares.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["part_id", "part_name", "engine_type", "stock_qty", "unit_price_usd"])
        writer.writerow(["P-101", "Fuel Injector Nozzle", "MAN B&W 6S50ME", "12", "580.00"])
        writer.writerow(["P-104", "Cylinder Head Exhaust Valve", "MAN B&W 6S50ME", "4", "1450.00"])
        writer.writerow(["P-302", "Piston Ring Set", "Wartsila 32", "20", "320.00"])

    return hr_dir, marine_dir


@pytest.mark.asyncio
async def test_domain_a_hr_policy_assistant(tmp_path: Path):
    """End-to-end test on Domain A: HR Leave Policy Assistant."""
    hr_dir, _ = setup_multi_domain_data(tmp_path)

    # 1. Ingestion & Retrieval
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(hr_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    # 2. Intake & Groundability
    interviewer = IntakeInterviewer()
    brief = "Build an HR assistant for Singapore office leave policies."
    answers = interviewer.conduct_interview(brief, "HR docs", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "HR docs", answers)
    reqs.must_answer_topics = [
        "Full-time employees paid annual leave days",
        "Submarine propulsion reactor coolant procedure",  # unsupported
    ]

    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)
    assert report.supported_count == 1
    assert report.unsupported_count == 1

    # 3. Agent Generation
    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"txt"},
    )
    assert any("Submarine propulsion" in r for r in agent_def.refusal_boundaries)
    assert "current_datetime" in [t.tool_name for t in agent_def.tools]
    assert "calculator" not in [t.tool_name for t in agent_def.tools]

    # 4. Runner Execution
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CurrentDateTool())

    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)

    # Grounded query
    trace1 = await runner.run_turn("How many days of paid annual leave do full-time employees get?")
    assert trace1.response.refusal is False
    assert trace1.response.grounded is True
    assert len(trace1.response.citations) >= 1
    assert trace1.response.citations[0].filename == "singapore_benefits.txt"
    assert "18 days of paid annual leave" in trace1.response.response

    # Unsupported query
    trace2 = await runner.run_turn("Explain the submarine propulsion reactor coolant procedure")
    assert trace2.response.refusal is True
    assert "outside my approved scope" in trace2.response.response


@pytest.mark.asyncio
async def test_domain_b_maritime_procurement_assistant(tmp_path: Path):
    """End-to-end test on Domain B: Maritime Spares Procurement Assistant."""
    _, marine_dir = setup_multi_domain_data(tmp_path)

    # 1. Ingestion & Retrieval
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(marine_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    # 2. Intake & Groundability
    interviewer = IntakeInterviewer()
    brief = "Build a procurement assistant to check spare parts stock and calculate purchase costs."
    answers = interviewer.conduct_interview(brief, "Spares CSV", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "Spares CSV", answers)
    reqs.must_answer_topics = [
        "Cylinder Head Exhaust Valve P-104 stock and unit price",
        "Intergalactic hyperspace beacon alignment",  # unsupported
    ]

    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)
    assert report.supported_count == 1
    assert report.unsupported_count == 1

    # 3. Agent Generation
    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"csv"},
    )
    assert "csv_lookup" in [t.tool_name for t in agent_def.tools]
    assert "calculator" in [t.tool_name for t in agent_def.tools]

    # 4. Runner Execution
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CSVLookupTool(allowed_root=tmp_path))

    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)

    # Grounded query with arithmetic calculation
    trace1 = await runner.run_turn("Check P-104 valve details and calculate total cost for 4 * 1450")
    assert trace1.response.refusal is False
    assert trace1.response.grounded is True
    assert len(trace1.response.citations) >= 1
    assert trace1.response.citations[0].filename == "vessel_spares.csv"
    assert trace1.response.citations[0].row_number == 2
    # Verify calculator executed
    assert len(trace1.response.tools_called) >= 1
    calc_call = next(t for t in trace1.response.tools_called if t.tool_name == "calculator")
    assert calc_call.output == 5800

    # Unsupported query
    trace2 = await runner.run_turn("What is the procedure for intergalactic hyperspace beacon alignment?")
    assert trace2.response.refusal is True


@pytest.mark.live_llm
@pytest.mark.asyncio
async def test_live_ollama_generic_runner_if_online(tmp_path: Path):
    """Verify live inference using local Ollama model llama3.2:3b if active."""
    ollama_client = OllamaClient(model="llama3.2:3b")
    health = await ollama_client.check_health()
    if health.status.value != "ONLINE":
        pytest.skip("Local Ollama daemon is offline")

    _, marine_dir = setup_multi_domain_data(tmp_path)
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(marine_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())

    agent_def = DeclarativeAgentGenerator.generate(
        requirements=StructuredRequirements(
            project_name="Marine Assistant",
            brief="Vessel parts",
            scope="Parts inquiry",
            target_audience="Engineers",
            tone="Concise",
            must_answer_topics=["P-101 nozzle"],
        ),
        groundability_report=GroundabilityGuard(index=index).evaluate_requirements(
            StructuredRequirements(
                project_name="Marine Assistant",
                brief="Vessel parts",
                scope="Parts inquiry",
                target_audience="Engineers",
                tone="Concise",
                must_answer_topics=["P-101 nozzle"],
            )
        ),
        corpus_file_types={"csv"},
    )

    runner = AgentRunner(
        agent_def=agent_def,
        retriever=retriever,
        gateway=gateway,
        llm_client=ollama_client,
    )

    trace = await runner.run_turn("What is the part number and price for Fuel Injector Nozzle?")
    assert trace.response is not None
    assert trace.latency_ms > 0
