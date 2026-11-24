"""Base parser interface and parser exceptions."""

from abc import ABC, abstractmethod
from pathlib import Path
from forge.ingestion.models import Document


class IngestionError(Exception):
    """Base exception for document ingestion failures."""
    pass


class CorruptDocumentError(IngestionError):
    """Raised when a document is corrupted and cannot be parsed."""
    pass


class EmptyDocumentError(IngestionError):
    """Raised when a document has 0 bytes or contains only whitespace."""
    pass


class UnsupportedFormatError(IngestionError):
    """Raised when a document extension is unsupported."""
    pass


class BaseParser(ABC):
    """Abstract base class for all file format parsers."""

    @abstractmethod
    def parse(self, file_path: Path, doc_id: str) -> Document:
        """Parse the given file and return a Document model.

        Raises:
            CorruptDocumentError: If file is malformed or unreadable.
            EmptyDocumentError: If file yields zero text content.
        """
        pass
