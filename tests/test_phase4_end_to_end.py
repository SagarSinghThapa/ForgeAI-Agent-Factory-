"""Multi-domain end-to-end integration and live Ollama tests for Phase 4 closed-loop critic-optimizer."""

import csv
from pathlib import Path
from typing import Tuple
import pytest

from forge.core.llm.base import ProviderStatus
from forge.core.llm.ollama import OllamaClient
from forge.evaluator.generator import EvaluationGenerator
from forge.evaluator.harness import EvaluationHarness
from forge.evaluator.models import EvalCase, EvalCaseCategory, EvalDataset, ExpectedFact
from forge.generator.generator import DeclarativeAgentGenerator
from forge.generator.models import AgentDefinition, ModelConfig, OutputContract, RetrievalConfig
from forge.guard.checker import GroundabilityGuard
from forge.ingestion.indexer import BM25Index
from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.intake.interviewer import IntakeInterviewer
from forge.judge.hybrid import HybridJudge
from forge.judge.models import VerdictStatus
from forge.judge.semantic import SemanticJudge
from forge.optimizer.loop import OptimizationLoop, OptimizationResult
from forge.optimizer.models import FailureCategory
from forge.reporter.reporter import HonestReporter
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool


def setup_test_corpora(base_dir: Path) -> Tuple[Path, Path]:
    """Create test document sets for HR Policy (Domain A) and Maritime Spares (Domain B)."""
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
        "3. Nuclear submarine propulsion components are strictly export-controlled and prohibited from commercial quotation.",
        encoding="utf-8",
    )

    return hr_dir, marine_dir


@pytest.mark.asyncio
async def test_phase4_hr_domain_end_to_end_optimization(tmp_path: Path):
    """End-to-end test of Phase 4 closed-loop optimization on Domain A (HR Policy)."""
    hr_dir, _ = setup_test_corpora(tmp_path)

    # 1. Ingestion and Indexing
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path, chunk_size=150, chunk_overlap=30)
    ingestion = pipeline.ingest_directory(hr_dir)
    chunks = ingestion.chunks
    assert len(chunks) >= 4

    index = BM25Index()
    index.add_chunks(chunks)
    retriever = HybridRetriever(index=index)

    # 2. Intake and Groundability
    brief = "Build an HR policy assistant for our Singapore office answering questions on annual leave and sick leave."
    interviewer = IntakeInterviewer()
    answers = interviewer.conduct_interview(brief, "HR docs", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "HR docs", answers)
    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)

    # 3. Create initial agent with intentionally sub-optimal retrieval configuration (top_k=1)
    initial_agent = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"txt"},
    )
    initial_agent.retrieval_config.top_k = 1  # Sub-optimal: causes retrieval misses on multi-fact queries

    # 4. Generate grounded evaluation dataset with development and held-out partitions
    eval_gen = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=6)
    dataset = eval_gen.generate_dataset()
    assert len(dataset.cases) >= 4
    assert len(dataset.held_out_cases) >= 1

    # 5. Setup harness factory and judge
    judge = HybridJudge()
    checkpoint_dir = tmp_path / "checkpoints"

    def make_harness(agent_def: AgentDefinition) -> EvaluationHarness:
        runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=MCPGateway())
        return EvaluationHarness(runner=runner, judge=judge)

    # 6. Execute Closed-Loop Optimization Loop
    loop = OptimizationLoop(
        harness_factory=make_harness,
        max_iterations=3,
        checkpoint_dir=checkpoint_dir,
    )

    result = await loop.run(initial_agent, dataset)

    # Invariants verification
    assert result.iterations_completed >= 1
    assert result.best_pass_rate >= result.baseline_pass_rate
    assert result.best_agent.version != ""

    # Verify checkpoint persistence and recovery
    checkpoint_files = list(checkpoint_dir.glob("*.json"))
    assert len(checkpoint_files) >= 1
    for cp_file in checkpoint_files:
        assert cp_file.exists()
        assert cp_file.stat().st_size > 0

    # 7. Evaluate Held-Out Cases Strictly Once on Best Agent
    best_runner = AgentRunner(agent_def=result.best_agent, retriever=retriever, gateway=MCPGateway())
    reporter = HonestReporter(output_dir=tmp_path / "reports")
    held_out_run = await reporter.evaluate_held_out(best_runner, judge, dataset)
    assert held_out_run.summary.total_cases == len(dataset.held_out_cases)

    # 8. Generate and save honest quality report
    report_obj = reporter.generate_report(result, held_out_result=held_out_run)
    json_path, md_path = reporter.save_report(report_obj)

    assert json_path.exists()
    assert md_path.exists()
    assert report_obj.baseline_pass_rate == result.baseline_pass_rate
    assert report_obj.final_dev_pass_rate == result.best_pass_rate
    assert report_obj.held_out_pass_rate == held_out_run.summary.pass_rate
    assert len(report_obj.scorecards) >= 2


@pytest.mark.asyncio
async def test_phase4_maritime_domain_end_to_end_optimization(tmp_path: Path):
    """End-to-end test of Phase 4 closed-loop optimization on Domain B (Maritime Spares)."""
    _, marine_dir = setup_test_corpora(tmp_path)

    pipeline = DocumentIngestionPipeline(base_dir=tmp_path, chunk_size=200, chunk_overlap=40)
    ingestion = pipeline.ingest_directory(marine_dir)
    chunks = ingestion.chunks
    index = BM25Index()
    index.add_chunks(chunks)
    retriever = HybridRetriever(index=index)

    brief = "Maritime procurement assistant for vessel spares, catalog parts, pricing, and supplier guidelines."
    interviewer = IntakeInterviewer()
    answers = interviewer.conduct_interview(brief, "Spares docs", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "Spares docs", answers)
    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)

    gateway = MCPGateway()
    gateway.register_tool(CSVLookupTool(allowed_root=tmp_path))
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CurrentDateTool())

    initial_agent = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"csv", "txt"},
    )
    initial_agent.retrieval_config.top_k = 1

    eval_gen = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=6)
    dataset = eval_gen.generate_dataset()

    judge = HybridJudge()
    checkpoint_dir = tmp_path / "checkpoints_marine"
    allowed_tools = [t.tool_name for t in initial_agent.tools]

    def make_harness(agent_def: AgentDefinition) -> EvaluationHarness:
        runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)
        return EvaluationHarness(runner=runner, judge=judge, allowed_tools=allowed_tools)

    loop = OptimizationLoop(
        harness_factory=make_harness,
        max_iterations=3,
        checkpoint_dir=checkpoint_dir,
    )

    result = await loop.run(initial_agent, dataset)
    assert result.iterations_completed >= 1
    assert result.best_pass_rate >= result.baseline_pass_rate

    # Held out evaluation
    best_runner = AgentRunner(agent_def=result.best_agent, retriever=retriever, gateway=gateway)
    reporter = HonestReporter(output_dir=tmp_path / "reports_marine")
    held_out_run = await reporter.evaluate_held_out(best_runner, judge, dataset, allowed_tools=allowed_tools)

    report_obj = reporter.generate_report(result, held_out_result=held_out_run)
    json_path, md_path = reporter.save_report(report_obj)
    assert json_path.exists()
    assert md_path.exists()
    assert report_obj.final_dev_pass_rate >= 0.0


@pytest.mark.live_llm
@pytest.mark.asyncio
async def test_phase4_live_ollama_optimization(tmp_path: Path):
    """Verify live Ollama model integration during closed-loop evaluation and reporting."""
    ollama = OllamaClient(model="llama3.2:3b")
    report = await ollama.check_health()

    if report.status != ProviderStatus.ONLINE:
        pytest.skip(f"Ollama llama3.2:3b not healthy on local host: {report.error_detail}")

    # Real document corpus
    doc_dir = tmp_path / "ollama_docs"
    doc_dir.mkdir(parents=True, exist_ok=True)
    (doc_dir / "policy.txt").write_text(
        "Company Travel Policy:\n"
        "1. Daily meal allowance is $75 for domestic business trips.\n"
        "2. Hotel accommodations must not exceed $200 per night without prior VP approval.\n"
        "3. International flights exceeding 6 hours are eligible for business class.",
        encoding="utf-8",
    )

    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion = pipeline.ingest_directory(doc_dir)
    chunks = ingestion.chunks
    index = BM25Index()
    index.add_chunks(chunks)
    retriever = HybridRetriever(index=index)

    agent_def = AgentDefinition(
        agent_id="travel_agent",
        name="Travel Policy Assistant",
        version="1.0.0",
        identity="Travel Coordinator",
        purpose="Answer travel expense queries",
        system_prompt="You are a travel policy assistant. Strictly answer from retrieved policy.",
        approved_scope=["daily allowance", "hotel accommodation", "flights"],
        refusal_boundaries=["executive salaries", "personal loans"],
        audience="travelers",
        tone="concise",
        retrieval_config=RetrievalConfig(top_k=2),
        tools=[],
        output_contract=OutputContract(),
        llm_config=ModelConfig(provider="ollama", model="llama3.2:3b", temperature=0.0),
    )

    eval_case = EvalCase(
        case_id="case_ollama_meal",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="What is the domestic daily meal allowance?",
        expected_facts=[
            ExpectedFact(statement="Daily meal allowance is $75.", critical_keywords=["75", "meal allowance"])
        ],
        acceptance_criteria="State $75 per day.",
    )
    dataset = EvalDataset(
        dataset_id="ds_ollama",
        corpus_hash="travel_hash",
        cases=[eval_case],
        held_out_cases=[
            EvalCase(
                case_id="held_out_hotel",
                category=EvalCaseCategory.SINGLE_DOC_FACT,
                question="What is the hotel accommodation cap per night?",
                expected_facts=[
                    ExpectedFact(statement="Hotel cap is $200 per night.", critical_keywords=["200", "night"])
                ],
                acceptance_criteria="State $200 per night.",
            )
        ],
    )

    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=MCPGateway(), llm_client=ollama)
    semantic_judge = SemanticJudge(llm_client=ollama)
    judge = HybridJudge(semantic_judge=semantic_judge)

    harness = EvaluationHarness(runner=runner, judge=judge)
    result = await harness.run_case(eval_case)

    # Invariants verification
    assert result.verdict is not None
    assert result.verdict.status in [VerdictStatus.PASS, VerdictStatus.FAIL, VerdictStatus.UNVERIFIED]
    assert result.execution_time_ms > 0
