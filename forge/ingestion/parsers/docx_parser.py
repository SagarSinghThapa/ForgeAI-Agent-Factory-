"""DOCX document parser using python-docx."""

from pathlib import Path
from typing import List
import docx

from forge.ingestion.models import Document
from forge.ingestion.parsers.base import BaseParser, CorruptDocumentError, EmptyDocumentError


class DOCXParser(BaseParser):
    """Parses DOCX documents including body paragraphs and table cell text."""

    def parse(self, file_path: Path, doc_id: str) -> Document:
        file_path = Path(file_path)
        if not file_path.exists():
            raise CorruptDocumentError(f"DOCX file does not exist: {file_path}")

        try:
            doc = docx.Document(str(file_path))
            text_blocks: List[str] = []

            for p in doc.paragraphs:
                cleaned = p.text.strip()
                if cleaned:
                    text_blocks.append(cleaned)

            for table in doc.tables:
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_cells:
                        text_blocks.append(" | ".join(row_cells))

            combined_text = "\n".join(text_blocks).strip()
            if not combined_text:
                raise EmptyDocumentError(f"DOCX contains no extractable text: {file_path.name}")

            return Document(
                doc_id=doc_id,
                filename=file_path.name,
                filepath=str(file_path.resolve()),
                doc_type="docx",
                raw_text=combined_text,
                metadata={"paragraphs_count": len(doc.paragraphs), "tables_count": len(doc.tables)},
            )
        except Exception as exc:
            if isinstance(exc, EmptyDocumentError):
                raise
            raise CorruptDocumentError(f"Failed to parse corrupt DOCX {file_path.name}: {exc}") from exc
