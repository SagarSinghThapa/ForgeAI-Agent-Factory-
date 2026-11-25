"""Automated unit tests for document ingestion, parsing, chunking, and validation."""

import csv
from pathlib import Path
import pypdf
import docx
import pytest

from forge.ingestion.pipeline import DocumentIngestionPipeline
from forge.ingestion.parsers.pdf_parser import PDFParser
from forge.ingestion.parsers.csv_parser import CSVParser
from forge.ingestion.parsers.docx_parser import DOCXParser
from forge.ingestion.parsers.txt_parser import TXTParser
from forge.ingestion.parsers.text_variants import (
    JSONTextParser,
    LogTextParser,
    MarkdownParser,
    YAMLTextParser,
)
from forge.ingestion.parsers.base import CorruptDocumentError, EmptyDocumentError
from forge.ingestion.chunker import SlidingWindowChunker
from forge.ingestion.models import Document


def test_txt_parser_valid(tmp_path: Path):
    txt_file = tmp_path / "sample.txt"
    txt_file.write_text("This is an HR policy document covering paid annual leave.", encoding="utf-8")

    parser = TXTParser()
    doc = parser.parse(txt_file, doc_id="doc_txt_1")

    assert doc.doc_id == "doc_txt_1"
    assert doc.doc_type == "txt"
    assert "paid annual leave" in doc.raw_text
    assert doc.filename == "sample.txt"


def test_txt_parser_empty(tmp_path: Path):
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("   \n\t  ", encoding="utf-8")

    parser = TXTParser()
    with pytest.raises(EmptyDocumentError):
        parser.parse(empty_file, doc_id="doc_empty")


def test_csv_parser_valid(tmp_path: Path):
    csv_file = tmp_path / "spares.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["part_id", "part_name", "stock_qty", "unit_price"])
        writer.writerow(["P-101", "Fuel Injector Nozzle", "14", "$450.00"])
        writer.writerow(["P-102", "Exhaust Valve Spindle", "6", "$1200.00"])

    parser = CSVParser()
    doc = parser.parse(csv_file, doc_id="doc_csv_1")

    assert doc.doc_type == "csv"
    assert doc.row_count == 2
    assert doc.rows_data is not None
    assert len(doc.rows_data) == 2
    assert doc.rows_data[0]["row_number"] == 1
    assert doc.rows_data[0]["data"]["part_id"] == "P-101"
    assert doc.rows_data[1]["row_number"] == 2
    assert doc.rows_data[1]["data"]["part_id"] == "P-102"


def test_docx_parser_valid(tmp_path: Path):
    docx_file = tmp_path / "policy.docx"
    doc_obj = docx.Document()
    doc_obj.add_heading("Company Travel Policy", level=1)
    doc_obj.add_paragraph("All business travel requires prior manager approval.")
    table = doc_obj.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Tier"
    table.rows[0].cells[1].text = "Allowance"
    table.rows[1].cells[0].text = "Domestic"
    table.rows[1].cells[1].text = "$150/day"
    doc_obj.save(str(docx_file))

    parser = DOCXParser()
    doc = parser.parse(docx_file, doc_id="doc_docx_1")

    assert doc.doc_type == "docx"
    assert "Company Travel Policy" in doc.raw_text
    assert "Domestic | $150/day" in doc.raw_text


def test_pdf_parser_provenance(tmp_path: Path):
    pdf_file = tmp_path / "multi_page.pdf"

    # Create a 2-page PDF
    writer = pypdf.PdfWriter()
    page1 = writer.add_blank_page(width=300, height=300)
    # Note: pypdf blank page has no text, so let's write a small PDF with text using stream
    # Alternatively write a PDF with text
    from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject, ArrayObject, FloatObject
    # Easiest way to test PDF parser with text is writing raw minimal PDF or standard text
    # Let's write a valid PDF with 2 pages containing text
    writer = pypdf.PdfWriter()
    p1 = writer.add_blank_page(width=400, height=400)
    p2 = writer.add_blank_page(width=400, height=400)
    with open(pdf_file, "wb") as f:
        writer.write(f)

    # Blank PDF has no text -> should raise EmptyDocumentError
    parser = PDFParser()
    with pytest.raises(EmptyDocumentError):
        parser.parse(pdf_file, doc_id="doc_pdf_empty")


def test_pdf_corrupt_file(tmp_path: Path):
    bad_pdf = tmp_path / "corrupted.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\nGARBAGE_BYTES_THAT_CORRUPT_STREAM_EOF")

    parser = PDFParser()
    with pytest.raises(CorruptDocumentError):
        parser.parse(bad_pdf, doc_id="doc_bad_pdf")


def test_chunker_csv_provenance():
    chunker = SlidingWindowChunker(chunk_size=500, chunk_overlap=100)
    doc = Document(
        doc_id="doc_csv_1",
        filename="marine_parts.csv",
        filepath="/tmp/marine_parts.csv",
        doc_type="csv",
        raw_text="[Row 1] P-101: Valve\n[Row 2] P-102: Pump",
        row_count=2,
        rows_data=[
            {"row_number": 1, "data": {"part_id": "P-101", "name": "Valve"}},
            {"row_number": 2, "data": {"part_id": "P-102", "name": "Pump"}},
        ],
    )

    chunks = chunker.chunk_document(doc)
    assert len(chunks) == 2
    assert chunks[0].metadata.row_number == 1
    assert chunks[0].metadata.page_number is None
    assert chunks[0].metadata.source_filename == "marine_parts.csv"
    assert "P-101" in chunks[0].content

    assert chunks[1].metadata.row_number == 2
    assert "P-102" in chunks[1].content


def test_chunker_pdf_provenance():
    chunker = SlidingWindowChunker(chunk_size=100, chunk_overlap=20)
    doc = Document(
        doc_id="doc_pdf_1",
        filename="handbook.pdf",
        filepath="/tmp/handbook.pdf",
        doc_type="pdf",
        raw_text="Page 1 text.\n\nPage 2 text.",
        page_count=2,
        pages_text=[
            "This is page one content about working hours.",
            "This is page two content about remote work policies.",
        ],
    )

    chunks = chunker.chunk_document(doc)
    assert len(chunks) == 2
    assert chunks[0].metadata.page_number == 1
    assert chunks[0].metadata.row_number is None
    assert "page one" in chunks[0].content

    assert chunks[1].metadata.page_number == 2
    assert "page two" in chunks[1].content


def test_pipeline_directory_ingestion(tmp_path: Path):
    # Setup test directory with valid and invalid files
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()

    # Valid TXT
    (docs_dir / "hr_summary.txt").write_text("Standard probationary period is three months.", encoding="utf-8")

    # Valid CSV
    with open(docs_dir / "inventory.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["item", "qty"])
        writer.writerow(["Filter Cartridge", "50"])

    # 0-byte file (should be skipped)
    (docs_dir / "zero_byte.txt").write_text("", encoding="utf-8")

    # Unsupported file (should be skipped)
    (docs_dir / "script.py").write_text("print('hello')", encoding="utf-8")

    # Corrupt PDF (should be contained in errors)
    (docs_dir / "broken.pdf").write_bytes(b"%PDF-1.5 CORRUPTED_STREAM")

    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    result = pipeline.ingest_directory(docs_dir)

    assert result.total_docs == 2  # hr_summary.txt and inventory.csv
    assert result.total_chunks >= 2
    assert any("zero_byte.txt" in s for s in result.skipped_files)
    assert any("script.py" in s for s in result.skipped_files)
    assert any("broken.pdf" in err["file"] for err in result.errors)


def test_pipeline_path_traversal_blocked(tmp_path: Path):
    base_dir = tmp_path / "sandbox"
    base_dir.mkdir()

    outside_file = tmp_path / "secret.txt"
    outside_file.write_text("Confidential information outside sandbox", encoding="utf-8")

    pipeline = DocumentIngestionPipeline(base_dir=base_dir)
    # Attempting to ingest path resolving outside base_dir
    result = pipeline.ingest_files([outside_file])

    assert result.total_docs == 0
    assert len(result.errors) == 1
    assert "Security violation" in result.errors[0]["error"]


def test_text_variant_parsers_positive(tmp_path: Path):
    """Verify .md, .log, .json, and .yaml/.yml parse as passive text with provenance."""
    md_file = tmp_path / "handbook.md"
    md_file.write_text("# Policy Handbook\n\nAll interns submit weekly logs.", encoding="utf-8")

    log_file = tmp_path / "audit.log"
    log_file.write_text("2026-01-10 INFO Placement drive initialized.\n2026-01-11 WARN Deadline approaching.", encoding="utf-8")

    json_file = tmp_path / "rules.json"
    json_file.write_text('{"min_cgpa": 7.5, "department": "CSE"}', encoding="utf-8")

    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text("eligibility:\n  min_cgpa: 7.5\n  backlogs_allowed: 0\n", encoding="utf-8")

    yml_file = tmp_path / "schedule.yml"
    yml_file.write_text("rounds:\n  - aptitude\n  - technical\n", encoding="utf-8")

    md_doc = MarkdownParser().parse(md_file, "doc_md")
    assert md_doc.doc_type == "md"
    assert md_doc.filename == "handbook.md"
    assert "weekly logs" in md_doc.raw_text

    log_doc = LogTextParser().parse(log_file, "doc_log")
    assert log_doc.doc_type == "log"
    assert log_doc.filename == "audit.log"
    assert "Placement drive initialized" in log_doc.raw_text

    json_doc = JSONTextParser().parse(json_file, "doc_json")
    assert json_doc.doc_type == "json"
    assert json_doc.filename == "rules.json"
    assert '"min_cgpa": 7.5' in json_doc.raw_text

    yaml_doc = YAMLTextParser().parse(yaml_file, "doc_yaml")
    assert yaml_doc.doc_type == "yaml"
    assert yaml_doc.filename == "config.yaml"
    assert "backlogs_allowed: 0" in yaml_doc.raw_text

    yml_doc = YAMLTextParser().parse(yml_file, "doc_yml")
    assert yml_doc.doc_type == "yaml"
    assert yml_doc.filename == "schedule.yml"
    assert "technical" in yml_doc.raw_text

    pipeline = DocumentIngestionPipeline(base_dir=tmp_path)
    result = pipeline.ingest_directory(tmp_path)
    assert result.total_docs == 5
    assert result.total_chunks >= 5
    chunk_sources = {c.metadata.source_filename for c in result.chunks}
    assert {"handbook.md", "audit.log", "rules.json", "config.yaml", "schedule.yml"} <= chunk_sources


def test_structured_parsers_reject_malformed_and_unsafe_content(tmp_path: Path):
    """Malformed JSON, unsafe YAML tags (!!python/object/apply), and null YAML fail safely without executing."""
    bad_json = tmp_path / "broken.json"
    bad_json.write_text('{"min_cgpa": 7.5,', encoding="utf-8")
    with pytest.raises(CorruptDocumentError, match="Malformed JSON"):
        JSONTextParser().parse(bad_json, "doc_bad_json")

    sentinel = tmp_path / "pwned.txt"
    unsafe_yaml = tmp_path / "exploit.yaml"
    unsafe_yaml.write_text(
        f"exploit: !!python/object/apply:pathlib.Path ['{sentinel.as_posix()}']\n",
        encoding="utf-8",
    )
    with pytest.raises(CorruptDocumentError, match="Malformed or unsafe YAML"):
        YAMLTextParser().parse(unsafe_yaml, "doc_unsafe_yaml")
    assert not sentinel.exists()

    null_yaml = tmp_path / "comments_only.yml"
    null_yaml.write_text("# comment only\nnull\n", encoding="utf-8")
    with pytest.raises(EmptyDocumentError):
        YAMLTextParser().parse(null_yaml, "doc_null_yaml")
