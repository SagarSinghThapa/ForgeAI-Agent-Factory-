"""Passive, non-executing parsers for Markdown, JSON, YAML, and log text documents."""

import json
from pathlib import Path
from typing import Tuple

import yaml

from forge.ingestion.models import Document
from forge.ingestion.parsers.base import BaseParser, CorruptDocumentError, EmptyDocumentError

_FALLBACK_ENCODINGS: Tuple[str, ...] = ("utf-8-sig", "utf-8", "latin-1", "cp1252")


def _read_decoded_text(file_path: Path, encodings: Tuple[str, ...] = _FALLBACK_ENCODINGS) -> str:
    """Read text content safely without executing or evaluating file contents."""
    path = Path(file_path)
    if not path.exists():
        raise CorruptDocumentError(f"Document does not exist: {path}")

    for enc in encodings:
        try:
            with open(path, mode="r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue

    raise CorruptDocumentError(f"Unable to decode document with supported encodings: {path.name}")


class _PlainTextVariantParser(BaseParser):
    """Shared base for passive text variants preserving doc_type and filename provenance."""

    doc_type: str = "txt"

    def parse(self, file_path: Path, doc_id: str) -> Document:
        path = Path(file_path)
        cleaned_text = _read_decoded_text(path).strip()
        if not cleaned_text:
            raise EmptyDocumentError(f"{self.doc_type.upper()} file is empty: {path.name}")

        return Document(
            doc_id=doc_id,
            filename=path.name,
            filepath=str(path.resolve()),
            doc_type=self.doc_type,
            raw_text=cleaned_text,
            metadata={"char_count": len(cleaned_text), "source_format": self.doc_type},
        )


class MarkdownParser(_PlainTextVariantParser):
    """Parses Markdown (.md) documents as passive plain text."""

    doc_type = "md"


class LogTextParser(_PlainTextVariantParser):
    """Parses log (.log) files as passive plain text."""

    doc_type = "log"


class JSONTextParser(BaseParser):
    """Validates JSON syntax strictly and emits canonical passive text."""

    def parse(self, file_path: Path, doc_id: str) -> Document:
        path = Path(file_path)
        raw_content = _read_decoded_text(path, encodings=("utf-8-sig", "utf-8")).strip()
        if not raw_content:
            raise EmptyDocumentError(f"JSON file is empty: {path.name}")

        try:
            parsed = json.loads(raw_content)
        except json.JSONDecodeError as exc:
            raise CorruptDocumentError(f"Malformed JSON in {path.name}: {exc}") from exc

        canonical_text = json.dumps(parsed, indent=2, ensure_ascii=False).strip()
        if not canonical_text:
            raise EmptyDocumentError(f"JSON file produced empty content: {path.name}")

        return Document(
            doc_id=doc_id,
            filename=path.name,
            filepath=str(path.resolve()),
            doc_type="json",
            raw_text=canonical_text,
            metadata={"char_count": len(canonical_text), "source_format": "json"},
        )


class YAMLTextParser(BaseParser):
    """Validates YAML syntax strictly via yaml.safe_load and preserves passive text."""

    def parse(self, file_path: Path, doc_id: str) -> Document:
        path = Path(file_path)
        raw_content = _read_decoded_text(path, encodings=("utf-8-sig", "utf-8")).strip()
        if not raw_content:
            raise EmptyDocumentError(f"YAML file is empty: {path.name}")

        try:
            parsed = yaml.safe_load(raw_content)
        except yaml.YAMLError as exc:
            raise CorruptDocumentError(f"Malformed or unsafe YAML in {path.name}: {exc}") from exc

        if parsed is None:
            raise EmptyDocumentError(f"YAML file contains no data (null/comments only): {path.name}")

        return Document(
            doc_id=doc_id,
            filename=path.name,
            filepath=str(path.resolve()),
            doc_type="yaml",
            raw_text=raw_content,
            metadata={"char_count": len(raw_content), "source_format": "yaml"},
        )
