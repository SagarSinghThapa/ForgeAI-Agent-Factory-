"""Automated unit tests for pure-Python Okapi BM25 Index."""

from pathlib import Path
from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk, ChunkMetadata


def create_test_chunks():
    chunks = [
        Chunk(
            chunk_id="c_001",
            content="Employees in Singapore receive 18 days of paid annual leave per calendar year.",
            metadata=ChunkMetadata(
                doc_id="doc_hr",
                source_filename="hr_leave.pdf",
                doc_type="pdf",
                page_number=1,
                row_number=None,
                chunk_index=0,
                total_chunks=3,
                char_count=80,
            ),
        ),
        Chunk(
            chunk_id="c_002",
            content="Maternity leave is provided up to 16 weeks for eligible female employees.",
            metadata=ChunkMetadata(
                doc_id="doc_hr",
                source_filename="hr_leave.pdf",
                doc_type="pdf",
                page_number=2,
                row_number=None,
                chunk_index=1,
                total_chunks=3,
                char_count=73,
            ),
        ),
        Chunk(
            chunk_id="c_003",
            content="Marine Spare Part P-104-VALVE is a cylinder head exhaust valve with 4 units in stock.",
            metadata=ChunkMetadata(
                doc_id="doc_spares",
                source_filename="parts.csv",
                doc_type="csv",
                page_number=None,
                row_number=4,
                chunk_index=0,
                total_chunks=1,
                char_count=85,
            ),
        ),
    ]
    return chunks


def test_bm25_exact_keyword_ranking():
    chunks = create_test_chunks()
    index = BM25Index()
    index.add_chunks(chunks)

    # Query for "annual leave"
    results = index.query("annual leave", top_k=2)
    assert len(results) >= 1
    top_chunk, score = results[0]
    assert top_chunk.chunk_id == "c_001"
    assert score > 0.0
    assert top_chunk.metadata.page_number == 1
    assert top_chunk.metadata.source_filename == "hr_leave.pdf"


def test_bm25_part_number_tokenization():
    chunks = create_test_chunks()
    index = BM25Index()
    index.add_chunks(chunks)

    # Tokenizer should preserve hyphenated codes like P-104-VALVE
    results = index.query("P-104-VALVE", top_k=1)
    assert len(results) == 1
    top_chunk, score = results[0]
    assert top_chunk.chunk_id == "c_003"
    assert top_chunk.metadata.row_number == 4
    assert top_chunk.metadata.source_filename == "parts.csv"


def test_bm25_unmatched_query():
    chunks = create_test_chunks()
    index = BM25Index()
    index.add_chunks(chunks)

    results = index.query("submarine nuclear reactor", top_k=5)
    assert len(results) == 0


def test_bm25_save_and_load(tmp_path: Path):
    chunks = create_test_chunks()
    index = BM25Index()
    index.add_chunks(chunks)

    save_path = tmp_path / "bm25_index.json"
    index.save(save_path)
    assert save_path.exists()

    loaded_index = BM25Index.load(save_path)
    assert loaded_index.doc_count == 3
    assert "c_003" in loaded_index.chunks

    results = loaded_index.query("exhaust valve", top_k=1)
    assert len(results) == 1
    assert results[0][0].chunk_id == "c_003"
    assert results[0][0].metadata.row_number == 4
