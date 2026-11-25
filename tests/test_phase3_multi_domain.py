"""Multi-domain integration and live Ollama tests for Phase 3 evaluation engine."""

import csv
from pathlib import Path
from typing import Tuple
import pytest

from forge.core.llm.ollama import OllamaClient
from forge.evaluator.generator import EvaluationGenerator
from forge.evaluator.harness import EvaluationHarness
from forge.evaluator.models import EvalCaseCategory
from forge.generator.generator import DeclarativeAgentGenerator
from forge.guard.checker import GroundabilityGuard
from forge.ingestion.indexer import BM25Index
from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.intake.interviewer import IntakeInterviewer
from forge.judge.hybrid import HybridJudge
from forge.judge.models import VerdictStatus
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.models import AgentExecutionTrace, AgentResponse, Citation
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
    (hr_dir / "employee_handbook.txt").write_text(
        "Employee Handbook Section 4:\n"
        "1. Annual leave must be requested at least 14 days in advance through the HR portal.\n"
        "2. Up to 5 days of unused annual leave may be carried over to the next calendar year.\n"
        "3. Probationary employees undergo a 3 months review period before qualifying for paid medical leave.",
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

    (marine_dir / "supplier_guidelines.txt").write_text(
        "Marine Spare Parts Procurement Guidelines:\n"
        "1. Standard purchase orders require approved quotation from certified marine suppliers.\n"
        "2. Minimum order quantity for fuel injector nozzles P-101 is 2 units.\n"
        "3. Emergency vessel spares dispatch takes 48 hours for main sea ports.",
        encoding="utf-8",
    )

    return hr_dir, marine_dir


@pytest.mark.asyncio
async def test_phase3_domain_a_hr_policy_eval(tmp_path: Path):
    """End-to-end evaluation generation, execution, and judging on Domain A (HR Policy)."""
    hr_dir, _ = setup_multi_domain_data(tmp_path)

    # 1. Ingestion
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(hr_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    # 2. Intake & Groundability
    interviewer = IntakeInterviewer()
    brief = "Build an HR assistant for Singapore office leave policies and employee benefits."
    answers = interviewer.conduct_interview(brief, "HR docs", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "HR docs", answers)
    reqs.must_answer_topics = [
        "Full-time employees paid annual leave days",
        "Submarine nuclear propulsion coolant procedure",  # unsupported probe
    ]

    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)

    # 3. Agent Generation
    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"txt"},
    )

    # 4. Evaluation Generation
    generator = EvaluationGenerator(index=index, chunks=ingestion.chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()

    total_cases = len(dataset.cases) + len(dataset.held_out_cases)
    assert total_cases >= 20, f"Expected >= 20 cases, got {total_cases}"
    assert len(dataset.held_out_cases) >= 5

    # 5. Execution through EvaluationHarness
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CurrentDateTool())

    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)
    judge = HybridJudge()
    allowed_tools = [t.tool_name for t in agent_def.tools]

    harness = EvaluationHarness(runner=runner, judge=judge, allowed_tools=allowed_tools)

    # Run active evaluation set
    run_result = await harness.run_dataset(dataset, use_held_out=False)

    assert run_result.summary.total_cases == len(dataset.cases)
    assert run_result.summary.error_cases == 0
    # Must have passing cases on grounded policy questions
    assert run_result.summary.passed_cases > 0

    # Verify run result serialization
    run_file = tmp_path / "hr_eval_run.json"
    saved_path = run_result.save(run_file)
    assert saved_path.exists()


@pytest.mark.asyncio
async def test_phase3_domain_b_maritime_procurement_eval(tmp_path: Path):
    """End-to-end evaluation generation, execution, and judging on Domain B (Maritime Procurement)."""
    _, marine_dir = setup_multi_domain_data(tmp_path)

    # 1. Ingestion
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(marine_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    # 2. Intake & Groundability
    interviewer = IntakeInterviewer()
    brief = "Build a marine procurement assistant to check spare parts stock and calculate purchase costs."
    answers = interviewer.conduct_interview(brief, "Spares CSV", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "Spares CSV", answers)
    reqs.must_answer_topics = [
        "P-104 exhaust valve stock and pricing",
        "Intergalactic hyperspace beacon alignment",  # unsupported probe
    ]

    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)

    # 3. Agent Generation
    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"csv", "txt"},
    )
    assert "calculator" in [t.tool_name for t in agent_def.tools]
    assert "csv_lookup" in [t.tool_name for t in agent_def.tools]

    # 4. Evaluation Generation
    generator = EvaluationGenerator(index=index, chunks=ingestion.chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()

    total_cases = len(dataset.cases) + len(dataset.held_out_cases)
    assert total_cases >= 20

    # 5. Execution through EvaluationHarness
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CSVLookupTool(allowed_root=tmp_path))

    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)
    judge = HybridJudge()
    allowed_tools = [t.tool_name for t in agent_def.tools]

    harness = EvaluationHarness(runner=runner, judge=judge, allowed_tools=allowed_tools)

    run_result = await harness.run_dataset(dataset, use_held_out=False)

    assert run_result.summary.total_cases == len(dataset.cases)
    assert run_result.summary.error_cases == 0
    assert run_result.summary.passed_cases > 0


@pytest.mark.asyncio
async def test_phase3_adversarial_citation_and_claim_mismatch():
    """Adversarial test: verify that claiming incorrect facts with a real citation ID fails the judge."""
    from forge.evaluator.models import EvalCase, ExpectedFact, EvidenceProvenance

    case = EvalCase(
        case_id="adv_001",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="How many days of paid annual leave do full-time employees get?",
        expected_facts=[
            ExpectedFact(statement="18 days of paid annual leave", critical_keywords=["18"])
        ],
        expected_refusal=False,
        supporting_evidence=[
            EvidenceProvenance(
                document_id="doc_hr",
                filename="leave_policy.txt",
                chunk_id="real_chunk_01",
                snippet="Full-time employees are entitled to 18 days of paid annual leave.",
            )
        ],
        acceptance_criteria="Must state 18 days.",
    )

    # Adversarial agent trace: cites the real chunk, but claims 99 days!
    adversarial_trace = AgentExecutionTrace(
        trace_id="tr_adv_01",
        timestamp="2026-11-24T00:00:00Z",
        agent_id="adversarial_agent",
        user_query=case.question,
        retrieved_chunk_ids=["real_chunk_01"],
        response=AgentResponse(
            response="Full-time employees receive 99 days of paid annual leave.",  # False fact!
            citations=[
                Citation(
                    doc_id="doc_hr",
                    filename="leave_policy.txt",
                    chunk_id="real_chunk_01",  # Real chunk cited
                    excerpt="paid annual leave",
                    verified=True,
                )
            ],
            refusal=False,
            grounded=True,
        ),
        latency_ms=100.0,
    )

    judge = HybridJudge()
    verdict = await judge.judge(case, adversarial_trace)

    # Must FAIL because critical keyword "18" is absent from response
    assert verdict.status == VerdictStatus.FAIL
    assert verdict.overall_score < 0.50


@pytest.mark.live_llm
@pytest.mark.asyncio
async def test_phase3_live_ollama_eval_run_if_online(tmp_path: Path):
    """Verify live evaluation execution using local Ollama llama3.2:3b if active."""
    ollama_client = OllamaClient(model="llama3.2:3b")
    health = await ollama_client.check_health()
    if health.status.value != "ONLINE":
        pytest.skip("Local Ollama daemon is offline")

    hr_dir, _ = setup_multi_domain_data(tmp_path)
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(hr_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    interviewer = IntakeInterviewer()
    brief = "Build an HR assistant for Singapore office leave policies."
    answers = interviewer.conduct_interview(brief, "HR docs", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "HR docs", answers)
    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)

    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"txt"},
    )

    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CurrentDateTool())

    runner = AgentRunner(
        agent_def=agent_def,
        retriever=retriever,
        gateway=gateway,
        llm_client=ollama_client,
    )
    judge = HybridJudge()

    harness = EvaluationHarness(runner=runner, judge=judge)

    # Run a targeted evaluation subset through live Ollama
    generator = EvaluationGenerator(index=index, chunks=ingestion.chunks, requirements=reqs, target_count=5)
    dataset = generator.generate_dataset()
    dataset.cases = dataset.cases[:2]

    run_result = await harness.run_dataset(dataset, use_held_out=False)
    assert run_result.summary.total_cases == 2
    assert run_result.summary.average_latency_ms > 0
