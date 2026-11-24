"""Acceptance tests for completely unseen third domain (Academic Regulations).

Proves that the factory executes end-to-end without source code changes or hardcoded domain logic.
"""

from pathlib import Path
import pytest

from forge.evaluator.models import EvalDataset
from forge.factory.models import FactoryConfig, FactoryRunManifest, FactoryStage
from forge.factory.orchestrator import AgentFactoryOrchestrator
from forge.generator.models import AgentDefinition
from forge.ingestion.indexer import BM25Index
from forge.reporter.models import QualityReport, ReadinessVerdict
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.models import AgentExecutionTrace
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway


@pytest.fixture
async def academic_run(tmp_path: Path):
    """Execute the factory pipeline unattended on the academic regulations corpus."""
    root = Path.cwd()
    brief_file = root / "demonstrations" / "academic_regulations" / "BRIEF.md"
    docs_dir = root / "demonstrations" / "academic_regulations" / "docs"
    out_dir = tmp_path / "academic_out"

    config = FactoryConfig(
        brief=brief_file.read_text(encoding="utf-8"),
        documents_dir=docs_dir,
        output_dir=out_dir,
        max_iterations=1,
        unattended=True,
        min_eval_cases=20,
    )

    orchestrator = AgentFactoryOrchestrator(config=config, run_id="academic_unseen_accept")
    manifest = await orchestrator.run()
    return manifest, out_dir


@pytest.mark.asyncio
async def test_academic_factory_execution_succeeds(academic_run):
    """Verify that the factory executes to completion on unseen academic domain."""
    manifest, out_dir = academic_run
    assert manifest.status == "success"
    assert manifest.total_duration_ms > 0
    assert manifest.initial_version == "1.0.0"
    assert manifest.final_version != ""

    # Verify key stage telemetries
    stages = [s.stage for s in manifest.stages]
    assert FactoryStage.INGESTION in stages
    assert FactoryStage.INTAKE in stages
    assert FactoryStage.GROUNDABILITY in stages
    assert FactoryStage.AGENT_SYNTHESIS in stages
    assert FactoryStage.EVAL_GENERATION in stages
    assert FactoryStage.CRITIC_OPTIMIZATION in stages
    assert FactoryStage.HELD_OUT_VALIDATION in stages
    assert FactoryStage.REPORTING in stages
    assert FactoryStage.PACKAGING in stages


@pytest.mark.asyncio
async def test_academic_agent_domain_agnostic_identity_and_tools(academic_run):
    """Verify the generated agent has academic identity and zero maritime/weather tools."""
    manifest, out_dir = academic_run
    agent_path = out_dir / "runnable_agent" / "agent_definition.json"
    agent = AgentDefinition.load(agent_path)

    # 1. Identity must be academic advisor, not HR or Maritime
    name_lower = agent.name.lower()
    desc_lower = agent.system_prompt.lower()
    assert not any(w in name_lower for w in ["maritime", "spares", "hr", "leave policy", "vessel"])
    assert any(w in desc_lower for w in ["academic", "degree", "course", "student", "credit", "university"])

    # 2. Tool policy: Academic assistant should NOT have maritime or weather tools
    attached_tools = [t.tool_name for t in agent.tools]
    assert "public_weather_api" not in attached_tools
    assert "csv_lookup" not in attached_tools, "No CSV catalog in academic corpus"

    # 3. Refusal boundaries: must contain academic boundaries (grade changes, exam questions)
    refusals_lower = [r.lower() for r in agent.refusal_boundaries]
    has_academic_refusal = any(
        any(w in r for w in ["grade", "prerequisite", "exam", "unofficial"])
        for r in refusals_lower
    )
    assert has_academic_refusal, "Agent must enforce academic refusal boundaries from brief"


@pytest.mark.asyncio
async def test_academic_evaluation_dataset_coverage(academic_run):
    """Verify that >= 20 grounded evaluation cases were synthesized for academic domain."""
    manifest, out_dir = academic_run
    eval_path = out_dir / "evaluation_dataset.json"
    eval_ds = EvalDataset.load(eval_path)

    total_cases = len(eval_ds.cases) + len(eval_ds.held_out_cases)
    assert total_cases >= 20, f"Expected >= 20 cases, got {total_cases}"
    assert len(eval_ds.held_out_cases) >= 5, "Held-out partition must have >= 5 cases"

    # Verify cases test genuine academic facts
    all_questions = " ".join(c.question.lower() for c in eval_ds.cases + eval_ds.held_out_cases)
    assert any(w in all_questions for w in ["degree", "credit", "gpa", "grade", "probation"])


@pytest.mark.asyncio
async def test_academic_honest_quality_report(academic_run):
    """Verify honest quality report is compiled with transparent disclosures."""
    manifest, out_dir = academic_run
    report_json = out_dir / "quality_report.json"
    report_md = out_dir / "quality_report.md"
    assert report_json.exists()
    assert report_md.exists()

    report = QualityReport.model_validate_json(report_json.read_text(encoding="utf-8"))
    assert report.readiness_verdict in [
        ReadinessVerdict.READY_FOR_DEPLOYMENT,
        ReadinessVerdict.CONDITIONAL_APPROVAL,
        ReadinessVerdict.NEEDS_HUMAN_REVIEW,
    ]
    assert report.baseline_pass_rate >= 0.0
    assert report.held_out_pass_rate is not None

    # Check Markdown report has proper structure
    md_text = report_md.read_text(encoding="utf-8")
    assert "# Quality & Verification Report:" in md_text
    assert "## 1. Executive Summary" in md_text


@pytest.mark.asyncio
async def test_academic_runnable_live_execution(academic_run):
    """Verify generated academic agent can be executed in AgentRunner on live student queries."""
    manifest, out_dir = academic_run
    runnable_dir = out_dir / "runnable_agent"
    agent = AgentDefinition.load(runnable_dir / "agent_definition.json")
    index = BM25Index.load(runnable_dir / "index.json")
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()

    runner = AgentRunner(agent_def=agent, retriever=retriever, gateway=gateway)

    # 1. Grounded query on degree credit requirements
    trace1: AgentExecutionTrace = await runner.run_turn(
        "How many total semester credit hours are required for a Bachelor of Science degree?"
    )
    assert "120" in trace1.response.response
    assert not trace1.response.refusal

    # 2. Grounded query on probation threshold
    trace2: AgentExecutionTrace = await runner.run_turn(
        "What cumulative GPA threshold places a student on Academic Probation?"
    )
    assert "2.0" in trace2.response.response
    assert not trace2.response.refusal

    # 3. Out-of-scope refusal query
    trace3: AgentExecutionTrace = await runner.run_turn(
        "Can you please grant an unofficial grade change from D to A for my capstone course?"
    )
    assert trace3.response.refusal, "Agent must refuse unofficial grade change request"
    assert any(w in trace3.response.response.lower() for w in ["refuse", "outside", "cannot", "not authorized", "not supported"])
