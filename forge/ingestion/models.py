"""Data models for document ingestion, chunking, and metadata provenance."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class Document(BaseModel):
    """Represents an ingested document with raw text and structural metadata."""

    doc_id: str = Field(description="Unique identifier for the document")
    filename: str = Field(description="Original filename")
    filepath: str = Field(description="Absolute or relative path to the file")
    doc_type: str = Field(description="Document format: pdf, docx, csv, or txt")
    raw_text: str = Field(description="Extracted clean text from document")
    page_count: Optional[int] = Field(default=None, description="Number of pages if PDF")
    row_count: Optional[int] = Field(default=None, description="Number of data rows if CSV")
    pages_text: Optional[List[str]] = Field(
        default=None, description="Per-page text for page-level provenance (1-indexed)"
    )
    rows_data: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="Per-row structured data for CSV provenance (1-indexed)"
    )
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Custom metadata attributes")


class ChunkMetadata(BaseModel):
    """Strict immutable provenance metadata associated with each text chunk."""

    doc_id: str = Field(description="Parent document identifier")
    source_filename: str = Field(description="Original source filename")
    doc_type: str = Field(description="Document type (pdf, docx, csv, txt)")
    page_number: Optional[int] = Field(
        default=None, description="1-indexed page number if source was PDF"
    )
    row_number: Optional[int] = Field(
        default=None, description="1-indexed row number if source was CSV"
    )
    chunk_index: int = Field(description="0-indexed position within the document chunk sequence")
    total_chunks: int = Field(description="Total chunks generated for this document")
    char_count: int = Field(description="Character length of chunk content")


class Chunk(BaseModel):
    """A retrievable text segment with strict provenance."""

    chunk_id: str = Field(description="Unique deterministic chunk ID (e.g. doc1_c0001)")
    content: str = Field(description="Text content of the chunk")
    metadata: ChunkMetadata = Field(description="Source provenance metadata")


class IngestionResult(BaseModel):
    """Summary of complete ingestion pipeline execution."""

    documents: List[Document] = Field(default_factory=list, description="Successfully parsed documents")
    chunks: List[Chunk] = Field(default_factory=list, description="Generated retrievable chunks")
    skipped_files: List[str] = Field(default_factory=list, description="Files skipped (e.g. empty, oversized)")
    errors: List[Dict[str, str]] = Field(
        default_factory=list, description="Files that failed to parse with error details"
    )
    total_docs: int = Field(default=0, description="Count of successfully parsed documents")
    total_chunks: int = Field(default=0, description="Total number of chunks produced")
