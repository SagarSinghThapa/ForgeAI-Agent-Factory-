"""Provenance-preserving sliding window chunker."""

from typing import List
from forge.ingestion.models import Chunk, ChunkMetadata, Document


class SlidingWindowChunker:
    """Chunks documents while strictly preserving source provenance (page & row numbers)."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100):
        if chunk_overlap >= chunk_size:
            raise ValueError(f"chunk_overlap ({chunk_overlap}) must be strictly less than chunk_size ({chunk_size})")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(self, doc: Document) -> List[Chunk]:
        """Produce retrievable chunks from a Document with immutable provenance."""
        if doc.doc_type == "pdf" and doc.pages_text is not None:
            return self._chunk_pdf(doc)
        elif doc.doc_type == "csv" and doc.rows_data is not None:
            return self._chunk_csv(doc)
        else:
            return self._chunk_linear_text(doc)

    def _chunk_pdf(self, doc: Document) -> List[Chunk]:
        """Chunks PDF per page to maintain exact 1-indexed page number citations."""
        chunks: List[Chunk] = []
        chunk_idx = 0

        assert doc.pages_text is not None
        for page_idx, page_text in enumerate(doc.pages_text):
            page_number = page_idx + 1
            cleaned = page_text.strip()
            if not cleaned:
                continue

            if len(cleaned) <= self.chunk_size:
                c_id = f"{doc.doc_id}_c{chunk_idx:04d}"
                meta = ChunkMetadata(
                    doc_id=doc.doc_id,
                    source_filename=doc.filename,
                    doc_type="pdf",
                    page_number=page_number,
                    row_number=None,
                    chunk_index=chunk_idx,
                    total_chunks=0,  # backfilled after
                    char_count=len(cleaned),
                )
                chunks.append(Chunk(chunk_id=c_id, content=cleaned, metadata=meta))
                chunk_idx += 1
            else:
                # Sliding window within this page
                page_chunks = self._slide_text(cleaned)
                for p_chunk_text in page_chunks:
                    c_id = f"{doc.doc_id}_c{chunk_idx:04d}"
                    meta = ChunkMetadata(
                        doc_id=doc.doc_id,
                        source_filename=doc.filename,
                        doc_type="pdf",
                        page_number=page_number,
                        row_number=None,
                        chunk_index=chunk_idx,
                        total_chunks=0,
                        char_count=len(p_chunk_text),
                    )
                    chunks.append(Chunk(chunk_id=c_id, content=p_chunk_text, metadata=meta))
                    chunk_idx += 1

        # Backfill total_chunks
        total = len(chunks)
        for c in chunks:
            c.metadata.total_chunks = total
        return chunks

    def _chunk_csv(self, doc: Document) -> List[Chunk]:
        """Chunks CSV records preserving exact 1-indexed row number citations."""
        chunks: List[Chunk] = []
        assert doc.rows_data is not None

        for chunk_idx, row_item in enumerate(doc.rows_data):
            row_number = row_item.get("row_number", chunk_idx + 1)
            row_data = row_item.get("data", {})
            row_str = " | ".join(f"{k}: {v}" for k, v in row_data.items() if v)
            formatted_content = f"[{doc.filename} Row {row_number}] {row_str}"

            c_id = f"{doc.doc_id}_c{chunk_idx:04d}"
            meta = ChunkMetadata(
                doc_id=doc.doc_id,
                source_filename=doc.filename,
                doc_type="csv",
                page_number=None,
                row_number=row_number,
                chunk_index=chunk_idx,
                total_chunks=len(doc.rows_data),
                char_count=len(formatted_content),
            )
            chunks.append(Chunk(chunk_id=c_id, content=formatted_content, metadata=meta))

        return chunks

    def _chunk_linear_text(self, doc: Document) -> List[Chunk]:
        """Sliding window chunking for DOCX and TXT documents."""
        text = doc.raw_text.strip()
        if not text:
            return []

        text_segments = self._slide_text(text)
        total = len(text_segments)
        chunks: List[Chunk] = []

        for chunk_idx, segment in enumerate(text_segments):
            c_id = f"{doc.doc_id}_c{chunk_idx:04d}"
            meta = ChunkMetadata(
                doc_id=doc.doc_id,
                source_filename=doc.filename,
                doc_type=doc.doc_type,
                page_number=None,
                row_number=None,
                chunk_index=chunk_idx,
                total_chunks=total,
                char_count=len(segment),
            )
            chunks.append(Chunk(chunk_id=c_id, content=segment, metadata=meta))

        return chunks

    def _slide_text(self, text: str) -> List[str]:
        """Splits text into overlapping chunks along word or character boundaries."""
        if len(text) <= self.chunk_size:
            return [text]

        segments: List[str] = []
        start = 0
        text_len = len(text)
        step = self.chunk_size - self.chunk_overlap

        while start < text_len:
            end = min(start + self.chunk_size, text_len)
            segment = text[start:end].strip()
            if segment:
                segments.append(segment)
            if end >= text_len:
                break
            start += step

        return segments
