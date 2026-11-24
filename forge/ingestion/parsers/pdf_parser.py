"""PDF document parser using pypdf, tracking page provenance."""

from pathlib import Path
from typing import List
import pypdf
from pypdf.errors import PdfStreamError

from forge.ingestion.models import Document
from forge.ingestion.parsers.base import BaseParser, CorruptDocumentError, EmptyDocumentError


class PDFParser(BaseParser):
    """Parses PDF documents and preserves 1-indexed page texts."""

    def parse(self, file_path: Path, doc_id: str) -> Document:
        file_path = Path(file_path)
        if not file_path.exists():
            raise CorruptDocumentError(f"PDF file does not exist: {file_path}")

        try:
            reader = pypdf.PdfReader(str(file_path))
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    raise CorruptDocumentError(f"Encrypted PDF cannot be read without password: {file_path.name}")

            pages_text: List[str] = []
            all_text_parts: List[str] = []

            for idx, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                pages_text.append(text)
                if text.strip():
                    all_text_parts.append(text)

            combined_text = "\n\n".join(all_text_parts).strip()
            if not combined_text:
                raise EmptyDocumentError(f"PDF contains no extractable text: {file_path.name}")

            return Document(
                doc_id=doc_id,
                filename=file_path.name,
                filepath=str(file_path.resolve()),
                doc_type="pdf",
                raw_text=combined_text,
                page_count=len(reader.pages),
                pages_text=pages_text,
                metadata={"total_pages": len(reader.pages)},
            )
        except (PdfStreamError, Exception) as exc:
            if isinstance(exc, EmptyDocumentError):
                raise
            raise CorruptDocumentError(f"Failed to parse corrupt PDF {file_path.name}: {exc}") from exc
