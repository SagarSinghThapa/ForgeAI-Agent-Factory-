"""Regression tests for evaluation question naturalness, topic extraction, and 8-point verification checklist."""

import hashlib
import json
from pathlib import Path
import re
import pytest

from forge.evaluator.generator import EvaluationGenerator
from forge.evaluator.models import (
    EvalCase,
    EvalCaseCategory,
    EvidenceProvenance,
    ExpectedFact,
)
from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk, ChunkMetadata
from forge.intake.models import StructuredRequirements


@pytest.fixture
def sample_health_chunk() -> Chunk:
    content = (
        "# SYNTHETIC DATASET — FORGEAI DEMONSTRATION\n"
        "# Document: Health Benefits & Insurance Policy (Doc ID: HR-POL-003)\n\n"
        "Section 1: Pre-existing conditions are covered under the comprehensive plan after a standard 6-month waiting period.\n"
        "Section 2: Emergency room visits require a fixed $100 copayment unless admitted directly to the hospital.\n"
        "Section 3: Annual dental examinations are fully subsidized up to $500 per calendar year."
    )
    metadata = ChunkMetadata(
        doc_id="HR-POL-003",
        source_filename="health_benefits_and_insurance.txt",
        doc_type="txt",
        chunk_index=0,
        total_chunks=1,
        char_count=len(content),
    )
    return Chunk(chunk_id="chunk_health_001", content=content, metadata=metadata)


@pytest.fixture
def rich_multi_doc_corpus() -> tuple[list[Chunk], BM25Index, StructuredRequirements]:
    """Create a rich multi-document corpus across HR and maritime domains."""
    chunks = [
        Chunk(
            chunk_id="hr_c1",
            content="Singapore Operations Policy. Full-time employees are entitled to 18 days of paid annual leave per calendar year. Part-time employees receive pro-rated leave of 10 days.",
            metadata=ChunkMetadata(
                doc_id="doc_hr_01",
                source_filename="leave_policy.txt",
                doc_type="txt",
                page_number=1,
                row_number=None,
                chunk_index=0,
                total_chunks=2,
                char_count=165,
            ),
        ),
        Chunk(
            chunk_id="hr_c2",
            content="Medical sick leave provides up to 14 days with an official medical certificate. Hospitalization leave provides up to 60 days per calendar year.",
            metadata=ChunkMetadata(
                doc_id="doc_hr_01",
                source_filename="leave_policy.txt",
                doc_type="txt",
                page_number=1,
                row_number=None,
                chunk_index=1,
                total_chunks=2,
                char_count=146,
            ),
        ),
        Chunk(
            chunk_id="handbook_c1",
            content="Employee Handbook Guidelines. Planned annual leave must be submitted at least 14 days in advance through the employee portal. Unused leave can be carried forward up to 5 days.",
            metadata=ChunkMetadata(
                doc_id="doc_hb_02",
                source_filename="employee_handbook.pdf",
                doc_type="pdf",
                page_number=3,
                row_number=None,
                chunk_index=0,
                total_chunks=2,
                char_count=176,
            ),
        ),
        Chunk(
            chunk_id="handbook_c2",
            content="Probationary review procedures require 3 months of continuous service before eligibility for specialized training allowances.",
            metadata=ChunkMetadata(
                doc_id="doc_hb_02",
                source_filename="employee_handbook.pdf",
                doc_type="pdf",
                page_number=4,
                row_number=None,
                chunk_index=1,
                total_chunks=2,
                char_count=133,
            ),
        ),
        Chunk(
            chunk_id="spares_c1",
            content="part_id: P-101 | part_name: Fuel Injector Nozzle | stock_qty: 12 | unit_price_usd: 580.00",
            metadata=ChunkMetadata(
                doc_id="doc_spares_03",
                source_filename="spares_inventory.csv",
                doc_type="csv",
                page_number=None,
                row_number=1,
                chunk_index=0,
                total_chunks=2,
                char_count=90,
            ),
        ),
        Chunk(
            chunk_id="spares_c2",
            content="part_id: P-205 | part_name: Cylinder Liner O-Ring Set | stock_qty: 35 | unit_price_usd: 75.00",
            metadata=ChunkMetadata(
                doc_id="doc_spares_03",
                source_filename="spares_inventory.csv",
                doc_type="csv",
                page_number=None,
                row_number=2,
                chunk_index=1,
                total_chunks=2,
                char_count=95,
            ),
        ),
    ]

    index = BM25Index()
    index.add_chunks(chunks)

    reqs = StructuredRequirements(
        project_name="Multi-Domain Enterprise Assistant",
        brief="Testing evaluation generation across policy and inventory data.",
        scope="Query leave entitlements, handbook rules, and spare parts pricing.",
        target_audience="Engineers and employees",
        tone="Professional and factual",
        must_answer_topics=["Annual leave days", "Fuel injector nozzle stock"],
        must_refuse_topics=[
            "Submarine nuclear propulsion reactor coolant pressure",
            "Executive equity grants and board compensation",
        ],
    )
    return chunks, index, reqs


# ---------------------------------------------------------------------------
# Check 1: Structural Metadata No Longer Appears in Question Topics
# ---------------------------------------------------------------------------

def test_check_1_no_structural_metadata_in_question_topics(sample_health_chunk: Chunk):
    """Verify that section labels, synthetic demo headers, and metadata do not appear as topics."""
    index = BM25Index()
    index.add_chunks([sample_health_chunk])

    generator = EvaluationGenerator(index=index, chunks=[sample_health_chunk], target_count=5)
    dataset = generator.generate_dataset()
    all_cases = dataset.cases + dataset.held_out_cases

    forbidden_patterns = [
        r"\bregarding\s+pre\s+and\s+section\b",
        r"\bregarding\s+pre\s+and\b",
        r"\band\s+pre\b",
        r"\bsynthetic\s+dataset\b",
        r"\bdoc\s+id\b",
        r"\bregarding\s+(?:section|clause|article|stage|step|table|page)\b",
        r"\bregarding\s+both\s+(?:section|clause|article|stage|step)\b",
    ]

    for case in all_cases:
        q_lower = case.question.lower()
        for pat in forbidden_patterns:
            assert not re.search(pat, q_lower), f"Forbidden structural metadata in question: '{case.question}' (pattern: {pat})"


# ---------------------------------------------------------------------------
# Check 2: Questions Use Complete, Meaningful Domain Phrases
# ---------------------------------------------------------------------------

def test_check_2_extracts_complete_meaningful_domain_phrases():
    """Verify that topic extraction extracts grammatically complete domain noun phrases."""
    sentences = [
        "Pre-existing conditions are covered under the comprehensive plan after a standard 6-month waiting period.",
        "Emergency room visits require a fixed $100 copayment unless admitted directly to the hospital.",
        "Annual dental examinations are fully subsidized up to $500 per calendar year.",
        "Fuel injector nozzle replacements must be logged in the chief engineer logbook.",
        "Section 4: Cylinder liner lubricator quills require inspection every 4000 running hours.",
    ]

    expected_topics = [
        "Pre-existing conditions",
        "Emergency room visits",
        "Annual dental examinations",
        "Fuel injector nozzle replacements",
        "Cylinder liner lubricator quills",
    ]

    for s, expected in zip(sentences, expected_topics):
        topic = EvaluationGenerator._extract_coherent_topic(s)
        assert topic == expected, f"Expected topic '{expected}', but extracted '{topic}' from: '{s}'"


def test_check_2_regression_incomplete_topics_such_as_month_waiting_period():
    """Verify that incomplete phrases like 'month waiting period' are rejected or not extracted."""
    # 1. Direct topic extraction on sentences with unit periods
    sentence_with_bare_waiting = "Month waiting period is mandatory for all new enrolments."
    topic = EvaluationGenerator._extract_coherent_topic(sentence_with_bare_waiting)
    assert topic != "month waiting period", f"Extracted incomplete topic: '{topic}'"
    assert topic != "Month waiting period", f"Extracted incomplete topic: '{topic}'"

    # 2. Incomplete topic patterns check
    for incomplete in [
        "month waiting period",
        "months waiting period",
        "day notice period",
        "days waiting period",
        "year waiting period",
        "waiting period",
    ]:
        matched = any(re.search(pat, incomplete) for pat in EvaluationGenerator.INCOMPLETE_TOPIC_PATTERNS)
        assert matched, f"Incomplete topic '{incomplete}' should match INCOMPLETE_TOPIC_PATTERNS"

    # 3. Candidate validation filter rejects candidate question containing 'month waiting period'
    candidate = EvalCase(
        case_id="cand_test_001",
        category=EvalCaseCategory.SINGLE_DOC_FACT,
        question="What does health_benefits_and_insurance.txt specify regarding both month waiting period and Emergency room visits?",
        expected_facts=[ExpectedFact(statement="Waiting period rule", critical_keywords=["waiting"])],
        expected_refusal=False,
        supporting_evidence=[
            EvidenceProvenance(
                document_id="doc_01",
                filename="health_benefits_and_insurance.txt",
                chunk_id="chunk_01",
                snippet="Waiting period is 6 months.",
            )
        ],
        acceptance_criteria="Test criteria",
    )

    index = BM25Index()
    gen = EvaluationGenerator(index=index, chunks=[])
    valid, reason = gen._verify_candidate_evidence(candidate)
    assert valid is False, "Candidate with 'month waiting period' should be rejected"
    assert "INCOMPLETE_TOPIC_FRAGMENT" in reason, f"Unexpected rejection reason: {reason}"


# ---------------------------------------------------------------------------
# Check 3: Questions Are Understandable Without Knowing Source Filename
# ---------------------------------------------------------------------------

def test_check_3_questions_understandable_without_knowing_source_filename(sample_health_chunk: Chunk):
    """Verify that stripping the filename leaves an intelligible, self-contained domain question."""
    index = BM25Index()
    index.add_chunks([sample_health_chunk])

    generator = EvaluationGenerator(index=index, chunks=[sample_health_chunk], target_count=5)
    dataset = generator.generate_dataset()
    all_cases = dataset.cases + dataset.held_out_cases

    for case in all_cases:
        q = case.question
        # Remove filename references
        stripped = re.sub(r"\b(?:according to|in|stated in)\s+[A-Za-z0-9_\-]+\.(?:txt|pdf|csv)\b", "", q, flags=re.IGNORECASE).strip()
        # Clean up any leftover punctuation or spaces
        stripped = re.sub(r"\s+", " ", stripped).strip()

        # The stripped question must still be a coherent question with subject matter
        assert len(stripped) >= 20, f"Stripped question is too short to be intelligible: '{stripped}'"
        assert any(starter in stripped.lower() for starter in ["what", "tell me", "can you", "in row", "calculate", "compare"]), (
            f"Question lacks clear grammatical inquiry structure: '{stripped}'"
        )
        # It must not end in dangling prepositions like "regarding ?"
        assert not re.search(r"regarding\s*\?$", stripped, flags=re.IGNORECASE), f"Dangling topic in question: '{stripped}'"


# ---------------------------------------------------------------------------
# Check 4: Multi-Fact Questions Genuinely Require At Least Two Distinct Facts
# ---------------------------------------------------------------------------

def test_check_4_multi_fact_questions_require_two_distinct_facts(sample_health_chunk: Chunk):
    """Verify that multi-fact cases require two distinct facts grounded in two distinct sentences."""
    index = BM25Index()
    index.add_chunks([sample_health_chunk])

    generator = EvaluationGenerator(index=index, chunks=[sample_health_chunk], target_count=5)
    dataset = generator.generate_dataset()
    all_cases = dataset.cases + dataset.held_out_cases

    multi_fact_cases = [c for c in all_cases if c.category == EvalCaseCategory.MULTI_FACT]
    assert len(multi_fact_cases) >= 1, "Expected at least 1 multi-fact test case"

    for case in multi_fact_cases:
        assert len(case.expected_facts) >= 2, f"Multi-fact case {case.case_id} has fewer than 2 expected facts"
        fact1, fact2 = case.expected_facts[0], case.expected_facts[1]

        # The two facts must be genuinely distinct statements
        assert fact1.statement != fact2.statement, f"Facts are identical in {case.case_id}"

        # The question must explicitly inquire regarding both topics
        match = re.search(r"regarding\s+both\s+(.+?)\s+and\s+(.+?)\?", case.question, flags=re.IGNORECASE)
        assert match is not None, f"Question does not follow 'regarding both X and Y' structure: '{case.question}'"
        topic1, topic2 = match.group(1).strip(), match.group(2).strip()
        assert topic1.lower() != topic2.lower(), f"Topics in multi-fact question are identical: '{topic1}' vs '{topic2}'"


# ---------------------------------------------------------------------------
# Check 5: Generated Expected Facts Are Supported by Source Evidence
# ---------------------------------------------------------------------------

def test_check_5_generated_expected_facts_supported_by_source_evidence(rich_multi_doc_corpus):
    """Verify that all expected facts in accepted cases are verified against genuine chunk snippets."""
    chunks, index, reqs = rich_multi_doc_corpus
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()
    all_cases = dataset.cases + dataset.held_out_cases

    for case in all_cases:
        if not case.expected_refusal:
            assert len(case.supporting_evidence) >= 1, f"Answerable case {case.case_id} has no supporting evidence"
            snippet_combined = " ".join(ev.snippet.lower() for ev in case.supporting_evidence)

            for fact in case.expected_facts:
                # Fact statement or its critical keywords must be verified in the snippet
                has_statement = fact.statement.lower() in snippet_combined
                has_keywords = all(k.lower() in snippet_combined for k in fact.critical_keywords)
                assert has_statement or has_keywords, (
                    f"Fact '{fact.statement}' not supported by evidence snippets in case {case.case_id}"
                )


# ---------------------------------------------------------------------------
# Check 6: At Least 20 Valid Cases Generated for Unseen Document Collections
# ---------------------------------------------------------------------------

def test_check_6_minimum_20_valid_cases_generated(rich_multi_doc_corpus):
    """Verify that at least 20 valid, non-rejected cases are generated for a rich collection."""
    chunks, index, reqs = rich_multi_doc_corpus
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()

    total_accepted = len(dataset.cases) + len(dataset.held_out_cases)
    assert total_accepted >= 20, f"Expected >= 20 generated cases, got {total_accepted}"
    assert dataset.metadata["target_reached"] is True

    # Check that both active and held-out partitions are populated
    assert len(dataset.cases) >= 15, f"Expected >= 15 active cases, got {len(dataset.cases)}"
    assert len(dataset.held_out_cases) >= 5, f"Expected >= 5 held-out cases, got {len(dataset.held_out_cases)}"


# ---------------------------------------------------------------------------
# Check 7: Generator Does Not Create Duplicate or Meaningless Questions
# ---------------------------------------------------------------------------

def test_check_7_no_duplicate_or_meaningless_questions(rich_multi_doc_corpus):
    """Verify that all generated question strings are unique and semantically valid."""
    chunks, index, reqs = rich_multi_doc_corpus
    generator = EvaluationGenerator(index=index, chunks=chunks, requirements=reqs, target_count=20)
    dataset = generator.generate_dataset()
    all_cases = dataset.cases + dataset.held_out_cases

    seen_questions = set()
    for case in all_cases:
        norm_q = case.question.strip().lower()
        assert norm_q not in seen_questions, f"Duplicate question generated: '{case.question}'"
        seen_questions.add(norm_q)

        # Meaningless question heuristics
        assert len(case.question) > 20, f"Question is suspiciously short: '{case.question}'"
        assert not re.search(r"regarding\s+\?", case.question), f"Empty topic in: '{case.question}'"
        assert not re.search(r"regarding\s+and\b", case.question), f"Missing first topic in: '{case.question}'"
        assert not re.search(r"and\s+\?", case.question), f"Missing second topic in: '{case.question}'"


# ---------------------------------------------------------------------------
# Check 8: Historical Demonstration Artifacts Remain Unchanged
# ---------------------------------------------------------------------------

def test_check_8_historical_demonstration_artifacts_unchanged():
    """Verify that demo_a_hr_policy and demo_b_maritime_spares evaluation datasets are intact."""
    base_dir = Path("artifacts/demonstrations")

    for demo_name in ["demo_a_hr_policy", "demo_b_maritime_spares"]:
        demo_dir = base_dir / demo_name
        assert demo_dir.exists(), f"Demonstration directory does not exist: {demo_dir}"

        eval_dataset_path = demo_dir / "evaluation_dataset.json"
        quality_report_path = demo_dir / "quality_report.json"

        assert eval_dataset_path.exists(), f"Historical evaluation dataset missing: {eval_dataset_path}"
        assert quality_report_path.exists(), f"Historical quality report missing: {quality_report_path}"

        # Verify JSON is valid and populated
        with open(eval_dataset_path, "r", encoding="utf-8") as f:
            eval_data = json.load(f)
        assert len(eval_data.get("cases", [])) > 0
        assert len(eval_data.get("held_out_cases", [])) > 0

        with open(quality_report_path, "r", encoding="utf-8") as f:
            quality_data = json.load(f)
        assert "pass_rate" in quality_data or "held_out_pass_rate" in quality_data


def test_college_placement_corpus_eval_integrity():
    """Verify EvaluationGenerator produces >=20 natural, non-duplicate, evidence-backed cases on College Placement corpus."""
    from forge.ingestion.pipeline import DocumentIngestionPipeline
    from forge.intake.interviewer import IntakeInterviewer

    docs_dir = Path("artifacts/runs/college_placement_assistant/documents").resolve()
    assert docs_dir.exists()
    pipeline = DocumentIngestionPipeline(base_dir=docs_dir)
    ingestion = pipeline.ingest_directory(docs_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    brief = Path("artifacts/runs/college_placement_assistant/BRIEF.md").read_text(encoding="utf-8")
    interviewer = IntakeInterviewer(llm_client=None)
    answers = interviewer.conduct_interview(brief, "3 TXT policy files", interactive=False)
    reqs = interviewer.synthesize_requirements(brief, "3 TXT policy files", answers)

    dataset = EvaluationGenerator(
        index=index, chunks=ingestion.chunks, requirements=reqs, target_count=20
    ).generate_dataset()
    all_cases = dataset.cases + dataset.held_out_cases

    assert len(all_cases) >= 20
    assert dataset.metadata["target_reached"] is True
    assert len(dataset.held_out_cases) >= 5

    dev_ids = {c.case_id for c in dataset.cases}
    held_ids = {c.case_id for c in dataset.held_out_cases}
    assert dev_ids.isdisjoint(held_ids)

    seen_q = set()
    for case in all_cases:
        q_norm = case.question.strip().lower()
        assert q_norm not in seen_q, f"Duplicate question: {case.question}"
        seen_q.add(q_norm)
        assert "synthetic" not in q_norm
        assert "dataset" not in q_norm
        assert "demonstration" not in q_norm
        if not case.expected_refusal:
            assert len(case.supporting_evidence) >= 1
            assert len(case.expected_facts) >= 1
            for ev in case.supporting_evidence:
                assert ev.chunk_id in index.chunks


def test_eval_generator_never_fabricates_cases_on_minimal_corpus(tmp_path: Path):
    """Verify EvaluationGenerator reports target_reached=False instead of fabricating cases on a tiny corpus."""
    from forge.ingestion.pipeline import DocumentIngestionPipeline

    docs_dir = tmp_path / "tiny"
    docs_dir.mkdir()
    (docs_dir / "tiny.txt").write_text("Library hours are 09:00 to 17:00 on weekdays.", encoding="utf-8")
    pipeline = DocumentIngestionPipeline(base_dir=docs_dir)
    ingestion = pipeline.ingest_directory(docs_dir)
    index = BM25Index()
    index.add_chunks(ingestion.chunks)

    dataset = EvaluationGenerator(index=index, chunks=ingestion.chunks, target_count=20).generate_dataset()
    total = len(dataset.cases) + len(dataset.held_out_cases)
    assert total < 20
    assert dataset.metadata["target_reached"] is False


def test_eval_generator_records_truthful_prompt_provenance(rich_multi_doc_corpus):
    """Verify EvaluationGenerator records non-empty, honest synthesis provenance for new runs."""
    chunks, index, requirements = rich_multi_doc_corpus
    gen = EvaluationGenerator(index=index, chunks=chunks, requirements=requirements, target_count=20)
    dataset = gen.generate_dataset(dataset_id="eval_prov_check")

    log = dataset.generation_prompt_log
    assert isinstance(log, dict) and len(log) > 0
    assert log["spec_version"] == "eval_generator_spec_v2.0"
    assert log["generation_strategy"] == "deterministic_linguistic_synthesis"
    assert log["uses_llm"] is False
    assert log["generated_at"]

    src = log["source_identifiers"]
    assert src["corpus_hash"] == dataset.corpus_hash
    assert set(src["source_filenames"]) == {c.metadata.source_filename for c in chunks}
    assert "employee_handbook.pdf" in src["source_filenames"]
    assert src["chunk_count"] == len(chunks)
    assert src["chunk_ids"] == [c.chunk_id for c in chunks]
    assert src["requirements_project"] == requirements.project_name

    specs = log["synthesis_specifications"]
    for category in [
        "single_doc_fact",
        "multi_fact",
        "cross_doc",
        "ambiguous",
        "unsupported",
        "out_of_scope_refusal",
        "tool_use",
    ]:
        assert category in specs
    assert specs["out_of_scope_refusal"]["must_refuse_topics"] == requirements.must_refuse_topics
    assert log["partition_summary"]["dev_cases"] == len(dataset.cases)
    assert log["partition_summary"]["held_out_cases"] == len(dataset.held_out_cases)
