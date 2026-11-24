"""End-to-end integration tests for Phase 1: Ingestion -> Retrieval -> Intake -> Groundability Guard."""

import csv
from pathlib import Path
import docx
import pytest

from forge.core.llm.ollama import OllamaClient
from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.ingestion.indexer import BM25Index
from forge.intake.interviewer import IntakeInterviewer
from forge.guard.checker import GroundabilityGuard
from forge.guard.models import GroundabilityStatus


def setup_sample_corpus(base_dir: Path) -> Path:
    """Creates a realistic mixed multi-format document corpus (HR & Maritime spares)."""
    docs_dir = base_dir / "corpus"
    docs_dir.mkdir(parents=True, exist_ok=True)

    # 1. TXT HR policy
    (docs_dir / "hr_working_hours.txt").write_text(
        "Standard working hours are 40 hours per week from Monday to Friday, 9:00 AM to 6:00 PM. "
        "Overtime compensation is applicable only to non-exempt employees at 1.5x hourly rate.",
        encoding="utf-8",
    )

    # 2. DOCX HR leave policy
    doc_docx = docx.Document()
    doc_docx.add_heading("Leave and Time Off Policy", level=1)
    doc_docx.add_paragraph("Employees are entitled to 18 days of paid annual leave per calendar year.")
    doc_docx.add_paragraph("Compassionate leave is granted up to 3 consecutive days for immediate family.")
    doc_docx.save(str(docs_dir / "hr_leave_policy.docx"))

    # 3. CSV Maritime spares catalog
    csv_path = docs_dir / "spare_parts_catalog.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["part_number", "component_name", "compatible_engine", "stock_units", "unit_price_usd"])
        writer.writerow(["P-101-NOZZLE", "Fuel Injector Nozzle", "MAN B&W 6S50ME", "12", "580.00"])
        writer.writerow(["P-104-VALVE", "Exhaust Valve Spindle", "MAN B&W 6S50ME", "4", "1450.00"])
        writer.writerow(["P-302-GASKET", "Cylinder Head Gasket Set", "Wartsila 32", "25", "120.00"])

    return docs_dir


def test_phase1_end_to_end_pipeline(tmp_path: Path):
    """Verifies complete end-to-end flow: Ingest -> Index -> Intake -> Guard."""
    # 1. Setup multi-format documents
    docs_dir = setup_sample_corpus(tmp_path)

    # 2. Ingest documents through pipeline with security traversal enforcement
    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    ingestion_result = pipeline.ingest_directory(docs_dir)

    assert ingestion_result.total_docs == 3
    assert ingestion_result.total_chunks >= 3
    assert len(ingestion_result.errors) == 0

    # 3. Build pure-Python BM25 Index
    index = BM25Index()
    index.add_chunks(ingestion_result.chunks)
    assert index.doc_count >= 3

    # Verify CSV row-level provenance is preserved
    valve_results = index.query("P-104-VALVE", top_k=1)
    assert len(valve_results) == 1
    top_chunk, _ = valve_results[0]
    assert top_chunk.metadata.row_number == 2  # second data row (P-104-VALVE)
    assert top_chunk.metadata.source_filename == "spare_parts_catalog.csv"

    # 4. Intake Interviewer: analyze brief and generate questions
    brief = (
        "Create an intelligent Operations Assistant for vessel procurement officers "
        "to check marine spare part availability, compatible engines, and company HR travel rules."
    )

    interviewer = IntakeInterviewer()
    doc_summary = f"Indexed {ingestion_result.total_docs} files across HR and Spare Parts catalogs."
    questions = interviewer.generate_questions(brief, doc_summary)

    # Enforce strict question ceiling
    assert len(questions) <= 5
    assert len(questions) >= 1

    # 5. Conduct interview in unattended mode (zero blocking)
    answers = interviewer.conduct_interview(brief, doc_summary, interactive=False)
    assert len(answers) == len(questions)
    assert all(ans.is_default is True for ans in answers)

    # 6. Synthesize StructuredRequirements
    reqs = interviewer.synthesize_requirements(brief, doc_summary, answers)
    assert reqs.project_name is not None
    assert reqs.target_audience is not None
    assert reqs.tone is not None

    # Supplement requirements with specific test topics: 2 supported, 1 partially supported, 1 unsupported
    reqs.must_answer_topics = [
        "Fuel injector nozzle P-101-NOZZLE stock and compatible engine",  # Supported (CSV Row 1)
        "Annual leave entitlement in calendar year",                     # Supported (DOCX)
        "Expatriate housing allowance for overseas maritime contractors", # Unsupported in corpus
        "Quantum propulsion core replacement procedure",                 # Unsupported in corpus
    ]

    # 7. Groundability Guard audit
    guard = GroundabilityGuard(index=index)
    report = guard.evaluate_requirements(reqs)

    assert report.total_capabilities == 4
    assert report.supported_count == 2
    assert report.unsupported_count == 2
    assert report.all_supported is False

    # Check evidence citations on supported items
    supported_assessments = [a for a in report.assessments if a.status == GroundabilityStatus.SUPPORTED]
    assert len(supported_assessments) == 2

    # CSV citation check
    nozzle_assessment = next(a for a in supported_assessments if "P-101-NOZZLE" in a.capability)
    assert len(nozzle_assessment.evidence) >= 1
    assert nozzle_assessment.evidence[0].row_number == 1
    assert nozzle_assessment.evidence[0].filename == "spare_parts_catalog.csv"

    # Unsupported items check
    unsupported_assessments = [a for a in report.assessments if a.status == GroundabilityStatus.UNSUPPORTED]
    assert len(unsupported_assessments) == 2
    assert any("Quantum propulsion" in a.capability for a in unsupported_assessments)
    assert any("Expatriate housing allowance" in a.capability for a in unsupported_assessments)

    # Check that unsupported capabilities were synchronized to the requirements contract
    assert len(reqs.unsupported_requirements) >= 2

    # 8. Checkpoint review gate (unattended mode must never block)
    approved = guard.checkpoint_gate(report, auto_proceed=True)
    assert approved is True
    assert report.human_approved is True
    assert "Autonomous checkpoint passed" in report.review_notes
