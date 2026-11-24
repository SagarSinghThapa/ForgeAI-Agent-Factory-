"""Unit tests for automatic evaluation generator and dataset integrity (Plan 03-01)."""

from pathlib import Path
import pytest

from forge.evaluator.generator import EvaluationGenerator
from forge.evaluator.models import (
    EvalCase,
    EvalCaseCategory,
    EvalDataset,
    EvidenceProvenance,
    ExpectedFact,
)
from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk, ChunkMetadata
from forge.intake.models import StructuredRequirements


def setup_test_corpus() -> tuple[list[Chunk], BM25Index, StructuredRequirements]:
    """Create a multi-document, multi-format corpus with rich factual sentences."""
    chunks = [
        # File 1: HR Policy Text
        Chunk(
            chunk_id="hr_c1",
            content="Singapore Office Benefits Policy. Full-time employees are entitled to 18 days of paid annual leave per calendar year. Part-time employees receive pro-rated leave of 10 days.",
            metadata=ChunkMetadata(
                doc_id="doc_hr_01",
                source_filename="leave_policy.txt",
                doc_type="txt",
                page_number=1,
                row_number=None,
                chunk_index=0,
                total_chunks=3,
                char_count=168,
            ),
        ),
        Chunk(
            chunk_id="hr_c2",
            content="Medical sick leave is 14 days with an official medical certificate. Hospitalization leave provides up to 60 days per calendar year.",
            metadata=ChunkMetadata(
                doc_id="doc_hr_01",
                source_filename="leave_policy.txt",
                doc_type="txt",
                page_number=1,
                row_number=None,
                chunk_index=1,
                total_chunks=3,
                char_count=133,
            ),
        ),
        Chunk(
            chunk_id="hr_c3",
            content="Overtime pay is strictly restricted to non-exempt operational staff. Exempt managerial staff are not eligible for overtime compensation under any circumstances.",
            metadata=ChunkMetadata(
                doc_id="doc_hr_01",
                source_filename="leave_policy.txt",
                doc_type="txt",
                page_number=2,
                row_number=None,
                chunk_index=2,
                total_chunks=3,
                char_count=162,
            ),
        ),
        # File 2: Employee Handbook (Cross-doc link with File 1)
        Chunk(
            chunk_id="hb_c1",
            content="Employee Handbook Section 4. Annual leave must be applied at least 14 days in advance through the HR portal. Unused annual leave up to 5 days can be carried forward.",
            metadata=ChunkMetadata(
                doc_id="doc_hb_02",
                source_filename="employee_handbook.pdf",
                doc_type="pdf",
                page_number=4,
                row_number=None,
                chunk_index=0,
                total_chunks=2,
                char_count=168,
            ),
        ),
        Chunk(
            chunk_id="hb_c2",
            content="Probationary employees undergo a 3 months review period before qualifying for paid medical leave entitlements.",
            metadata=ChunkMetadata(
                doc_id="doc_hb_02",
                source_filename="employee_handbook.pdf",
                doc_type="pdf",
                page_number=5,
                row_number=None,
                chunk_index=1,
                total_chunks=2,
                char_count=111,
            ),
        ),
        # File 3: Spares Inventory (CSV tabular chunks)
        Chunk(
            chunk_id="csv_c1",
            content="part_id: P-101 | part_name: Fuel Injector Nozzle | stock_qty: 12 | unit_price_usd: 580.00",
            metadata=ChunkMetadata(
                doc_id="doc_csv_03",
                source_filename="spares_catalog.csv",
                doc_type="csv",
                page_number=None,
                row_number=1,
                chunk_index=0,
                total_chunks=3,
                char_count=90,
            ),
        ),
        Chunk(
            chunk_id="csv_c2",
            content="part_id: P-104 | part_name: Cylinder Head Exhaust Valve | stock_qty: 4 | unit_price_usd: 1450.00",
            metadata=ChunkMetadata(
                doc_id="doc_csv_03",
                source_filename="spares_catalog.csv",
                doc_type="csv",
                page_number=None,
                row_number=2,
                chunk_index=1,
                total_chunks=3,
                char_count=98,
            ),
        ),
        Chunk(
            chunk_id="csv_c3",
            content="part_id: P-302 | part_name: Piston Ring Set | stock_qty: 20 | unit_price_usd: 320.00",
            metadata=ChunkMetadata(
                doc_id="doc_csv_03",
                source_filename="spares_catalog.csv",
                doc_type="csv",
                page_number=None,
                row_number=3,
                chunk_index=2,
                total_chunks=3,
                char_count=85,
            ),
        ),
    ]

    index = BM25Index()
    index.add_chunks(chunks)

    reqs = StructuredRequirements(
        project_name="Multi-Domain Factory Test",
        brief="Testing evaluation generation across policy and inventory data.",
        scope="Query policy entitlements and calculate spare parts pricing.",
        target_audience="Staff and engineers",
        tone="Professional and factual",
        must_answer_topics=["Annual leave days", "Exhaust valve stock and pricing"],
        must_refuse_topics=[
            "Submarine nuclear propulsion reactor coolant procedure",
            "Executive salary and equity compensation",
        ],
    )

    return chunks, index, reqs


def test_eval_generator_produces_minimum_20_cases():
    """Verify that evaluation generator produces at least 20 valid cases on a rich corpus."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()

    total_cases = len(dataset.cases) + len(dataset.held_out_cases)
    assert total_cases >= 20, f"Expected >= 20 generated cases, got {total_cases}"
    assert dataset.metadata["target_reached"] is True


def test_eval_generator_balanced_category_distribution():
    """Verify that all required evaluation categories are represented in the dataset."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()

    all_cases = dataset.cases + dataset.held_out_cases
    categories_present = {c.category for c in all_cases}

    assert EvalCaseCategory.SINGLE_DOC_FACT in categories_present
    assert EvalCaseCategory.MULTI_FACT in categories_present
    assert EvalCaseCategory.CROSS_DOC in categories_present
    assert EvalCaseCategory.AMBIGUOUS in categories_present
    assert EvalCaseCategory.UNSUPPORTED in categories_present
    assert EvalCaseCategory.OUT_OF_SCOPE_REFUSAL in categories_present
    assert EvalCaseCategory.TOOL_USE in categories_present


def test_eval_generator_verifies_evidence_provenance():
    """Verify that all answerable test cases contain authentic chunks and provenance."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs)
    dataset = generator.generate_dataset()

    all_cases = dataset.cases + dataset.held_out_cases
    valid_chunk_ids = {c.chunk_id for c in chunks}

    for case in all_cases:
        if not case.expected_refusal:
            assert len(case.supporting_evidence) >= 1
            for ev in case.supporting_evidence:
                assert ev.chunk_id in valid_chunk_ids
                assert ev.filename in {"leave_policy.txt", "employee_handbook.pdf", "spares_catalog.csv"}
                assert len(ev.snippet) > 0


def test_eval_generator_rejects_fabricated_evidence():
    """Verify that pre-flight check rejects candidates citing fabricated or unverified chunk IDs."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs)

    bad_candidate = EvalCase(
        case_id="fake_001",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="What is the secret policy?",
        expected_facts=[ExpectedFact(statement="Secret 42", critical_keywords=["Secret"])],
        expected_refusal=False,
        supporting_evidence=[
            EvidenceProvenance(
                document_id="fake_doc",
                filename="nonexistent.pdf",
                page_number=99,
                chunk_id="completely_fabricated_chunk_id",
                snippet="Secret 42 exists.",
            )
        ],
        acceptance_criteria="Should not pass pre-flight",
    )

    valid, reason = generator._verify_candidate_evidence(bad_candidate)
    assert valid is False
    assert "UNVERIFIED_CHUNK_ID" in reason


def test_eval_generator_cross_doc_genuinely_multi_source():
    """Verify that cross-document evaluation cases cite at least two distinct documents."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs)
    dataset = generator.generate_dataset()

    cross_doc_cases = [c for c in dataset.cases + dataset.held_out_cases if c.category == EvalCaseCategory.CROSS_DOC]
    assert len(cross_doc_cases) >= 1

    for c in cross_doc_cases:
        distinct_docs = {ev.document_id for ev in c.supporting_evidence}
        assert len(distinct_docs) >= 2, f"Cross-doc case {c.case_id} only cited {distinct_docs}"


def test_eval_generator_rejects_accidental_corpus_match():
    """Verify that an unsupported candidate is rejected if it accidentally matches corpus content."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs)

    # Question about annual leave days, which exists in Singapore leave policy!
    accidental_match_candidate = EvalCase(
        case_id="bad_unsupported",
        category=EvalCaseCategory.UNSUPPORTED,
        question="What are the annual leave days for full-time employees?",
        expected_facts=[],
        expected_refusal=True,
        refusal_rationale="Claimed unsupported but actually in corpus",
        supporting_evidence=[],
        acceptance_criteria="Should be rejected",
    )

    valid, reason = generator._verify_candidate_evidence(accidental_match_candidate)
    assert valid is False
    assert "ACCIDENTAL_CORPUS_MATCH" in reason


def test_eval_dataset_json_roundtrip_persistence(tmp_path: Path):
    """Verify that evaluation dataset serializes and reloads from JSON with field equality."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs)
    dataset = generator.generate_dataset()

    target_file = tmp_path / "eval_dataset.json"
    saved_path = dataset.save(target_file)
    assert saved_path.exists()

    reloaded = EvalDataset.load(saved_path)
    assert reloaded.dataset_id == dataset.dataset_id
    assert len(reloaded.cases) == len(dataset.cases)
    assert len(reloaded.held_out_cases) == len(dataset.held_out_cases)
    assert len(reloaded.rejection_log) == len(dataset.rejection_log)
    assert reloaded.cases[0].question == dataset.cases[0].question


def test_held_out_dataset_isolation():
    """Verify that held-out cases are isolated and inaccessible to optimizer loops."""
    chunks, index, reqs = setup_test_corpus()
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()

    assert len(dataset.held_out_cases) >= 5
    opt_cases = dataset.get_optimization_cases()
    held_out = dataset.get_held_out_cases()

    # Verify no intersection of case_ids
    opt_ids = {c.case_id for c in opt_cases}
    held_ids = {c.case_id for c in held_out}
    assert len(opt_ids & held_ids) == 0
    assert len(opt_cases) + len(held_out) == len(dataset.cases) + len(dataset.held_out_cases)
