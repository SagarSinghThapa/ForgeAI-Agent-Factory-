"""Plain text parser supporting UTF-8 and legacy encodings."""

from pathlib import Path

from forge.ingestion.models import Document
from forge.ingestion.parsers.base import BaseParser, CorruptDocumentError, EmptyDocumentError


class TXTParser(BaseParser):
    """Parses plain text documents with resilient encoding detection."""

    def parse(self, file_path: Path, doc_id: str) -> Document:
        file_path = Path(file_path)
        if not file_path.exists():
            raise CorruptDocumentError(f"TXT file does not exist: {file_path}")

        encodings = ["utf-8-sig", "utf-8", "latin-1", "cp1252"]
        content = None

        for enc in encodings:
            try:
                with open(file_path, mode="r", encoding=enc) as f:
                    content = f.read()
                break
            except UnicodeDecodeError:
                continue

        if content is None:
            raise CorruptDocumentError(f"Unable to decode text file with supported encodings: {file_path.name}")

        cleaned_text = content.strip()
        if not cleaned_text:
            raise EmptyDocumentError(f"Text file is empty: {file_path.name}")

        return Document(
            doc_id=doc_id,
            filename=file_path.name,
            filepath=str(file_path.resolve()),
            doc_type="txt",
            raw_text=cleaned_text,
            metadata={"char_count": len(cleaned_text)},
        )
