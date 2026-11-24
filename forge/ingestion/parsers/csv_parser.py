"""CSV tabular parser preserving 1-indexed row numbers."""

import csv
from pathlib import Path
from typing import Any, Dict, List

from forge.ingestion.models import Document
from forge.ingestion.parsers.base import BaseParser, CorruptDocumentError, EmptyDocumentError


class CSVParser(BaseParser):
    """Parses CSV tabular data into structured row records with row numbering."""

    def parse(self, file_path: Path, doc_id: str) -> Document:
        file_path = Path(file_path)
        if not file_path.exists():
            raise CorruptDocumentError(f"CSV file does not exist: {file_path}")

        try:
            # Try utf-8 first, fallback to latin-1
            encodings = ["utf-8-sig", "utf-8", "latin-1"]
            content = None
            for enc in encodings:
                try:
                    with open(file_path, mode="r", encoding=enc) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue

            if content is None or not content.strip():
                raise EmptyDocumentError(f"CSV file is empty: {file_path.name}")

            lines = [line for line in content.splitlines() if line.strip()]
            if not lines:
                raise EmptyDocumentError(f"CSV file has no non-empty rows: {file_path.name}")

            reader = csv.DictReader(lines)
            if not reader.fieldnames:
                raise EmptyDocumentError(f"CSV has no header columns: {file_path.name}")

            rows_data: List[Dict[str, Any]] = []
            formatted_text_rows: List[str] = []

            for row_idx, row in enumerate(reader, start=1):
                # Clean row values
                cleaned_row = {k.strip(): (v.strip() if v else "") for k, v in row.items() if k}
                rows_data.append({"row_number": row_idx, "data": cleaned_row})

                # Format representation: "Part_ID: P-101 | Description: Fuel Injector | Stock: 15"
                line_str = " | ".join(f"{k}: {v}" for k, v in cleaned_row.items() if v)
                formatted_text_rows.append(f"[Row {row_idx}] {line_str}")

            if not rows_data:
                raise EmptyDocumentError(f"CSV has headers but zero data rows: {file_path.name}")

            combined_text = "\n".join(formatted_text_rows)

            return Document(
                doc_id=doc_id,
                filename=file_path.name,
                filepath=str(file_path.resolve()),
                doc_type="csv",
                raw_text=combined_text,
                row_count=len(rows_data),
                rows_data=rows_data,
                metadata={
                    "columns": list(reader.fieldnames),
                    "total_rows": len(rows_data),
                },
            )
        except Exception as exc:
            if isinstance(exc, EmptyDocumentError):
                raise
            raise CorruptDocumentError(f"Failed to parse corrupt CSV {file_path.name}: {exc}") from exc
