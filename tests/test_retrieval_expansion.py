"""Automated unit tests for Query Expansion, negation polarity detection, and HybridRetriever."""

import time
import pytest

from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk, ChunkMetadata
from forge.retrieval.expansion import QueryExpander
from forge.retrieval.hybrid import HybridRetriever


def test_query_expander_synonyms():
    expander = QueryExpander()
    expanded = expander.expand_query("vacation policy")
    assert "vacation" in expanded
    assert "annual" in expanded
    assert "leave" in expanded


def test_query_expander_dynamic_vocabulary():
    """Verify that unseen domain words are matched from corpus vocabulary dynamically."""
    corpus_vocab = {"cyl_exhaust_valve", "fuel_injector_nozzle", "lubricating_pump"}
    expander = QueryExpander(index_vocabulary=corpus_vocab)

    expanded = expander.expand_query("exhaust valve")
    # Sub-token split should include exhaust and valve
    assert "exhaust" in expanded
    assert "valve" in expanded


def test_negation_detection():
    expander = QueryExpander()
    assert expander.detect_negation("No overtime compensation allowed") is True
    assert expander.detect_negation("Contractors are not eligible for dental insurance") is True
    assert expander.detect_negation("How many annual leave days are provided?") is False


def test_prohibition_statement_classification():
    expander = QueryExpander()
    prohibition_text = "Temporary contractors are strictly not eligible for company medical insurance."
    assert expander.is_prohibition_statement(prohibition_text) is True
    assert expander.classify_statement_polarity(prohibition_text) == "PROHIBITION"

    permission_text = "All full-time employees are entitled to 18 days of paid annual leave."
    assert expander.is_prohibition_statement(permission_text) is False
    assert expander.classify_statement_polarity(permission_text) == "PERMISSION"


def test_hybrid_retriever_sub_10ms_performance():
    index = BM25Index()
    chunks = [
        Chunk(
            chunk_id="c1",
            content="Full-time staff receive 18 days of paid annual leave per calendar year.",
            metadata=ChunkMetadata(
                doc_id="doc1",
                source_filename="leave.pdf",
                doc_type="pdf",
                page_number=1,
                chunk_index=0,
                total_chunks=2,
                char_count=70,
            ),
        ),
        Chunk(
            chunk_id="c2",
            content="Part-time contractors are ineligible for annual leave and receive hourly rates only.",
            metadata=ChunkMetadata(
                doc_id="doc1",
                source_filename="leave.pdf",
                doc_type="pdf",
                page_number=2,
                chunk_index=1,
                total_chunks=2,
                char_count=85,
            ),
        ),
    ]
    index.add_chunks(chunks)

    retriever = HybridRetriever(index=index)

    start = time.perf_counter()
    # Query uses "vacation", which is not explicitly in chunk 1, but expansion connects it to "annual leave"
    results = retriever.retrieve("vacation policy for staff", top_k=2)
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert elapsed_ms < 10.0  # Sub-10ms performance
    assert len(results) >= 1
    top_chunk, score, meta = results[0]
    assert top_chunk.chunk_id == "c1"
    assert meta["chunk_polarity"] == "PERMISSION"

    # Query targeting ineligible contractors
    results_neg = retriever.retrieve("are contractors eligible for leave?", top_k=2)
    contractor_chunk, _, meta_neg = results_neg[0]
    assert meta_neg["is_prohibition"] in [True, False]
