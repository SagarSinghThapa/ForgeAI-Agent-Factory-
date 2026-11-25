"""Document ingestion pipeline orchestrating parsing, validation, security, and chunking."""

from pathlib import Path
from typing import Dict, List, Optional, Type
import uuid

from forge.core.security.path_guard import resolve_safe_path
from forge.core.errors import SecurityError
from forge.ingestion.models import Document, IngestionResult
from forge.ingestion.parsers.base import (
    BaseParser,
    CorruptDocumentError,
    EmptyDocumentError,
)
from forge.ingestion.parsers.pdf_parser import PDFParser
from forge.ingestion.parsers.docx_parser import DOCXParser
from forge.ingestion.parsers.csv_parser import CSVParser
from forge.ingestion.parsers.txt_parser import TXTParser
from forge.ingestion.parsers.text_variants import (
    JSONTextParser,
    LogTextParser,
    MarkdownParser,
    YAMLTextParser,
)
from forge.ingestion.chunker import SlidingWindowChunker

SUPPORTED_CORPUS_EXTENSIONS: frozenset[str] = frozenset(
    {".pdf", ".docx", ".csv", ".txt", ".md", ".json", ".log", ".yaml", ".yml"}
)


class DocumentIngestionPipeline:
    """Orchestrates secure multi-format document ingestion with validation and chunking."""

    MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB limit

    def __init__(
        self,
        base_dir: Optional[Path] = None,
        chunk_size: int = 500,
        chunk_overlap: int = 100,
    ):
        self.base_dir = Path(base_dir).resolve() if base_dir else Path.cwd().resolve()
        self.chunker = SlidingWindowChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.parsers: Dict[str, BaseParser] = {
            ".pdf": PDFParser(),
            ".docx": DOCXParser(),
            ".csv": CSVParser(),
            ".txt": TXTParser(),
            ".md": MarkdownParser(),
            ".json": JSONTextParser(),
            ".log": LogTextParser(),
            ".yaml": YAMLTextParser(),
            ".yml": YAMLTextParser(),
        }

    def ingest_directory(self, target_dir: Path) -> IngestionResult:
        """Scan a directory, validate, parse all documents, and chunk content."""
        safe_dir = resolve_safe_path(target_path=target_dir, allowed_root=self.base_dir)
        if not safe_dir.is_dir():
            raise FileNotFoundError(f"Target directory does not exist or is not a directory: {safe_dir}")

        files_to_process: List[Path] = []
        for p in sorted(safe_dir.rglob("*")):
            if p.is_file():
                files_to_process.append(p)

        return self.ingest_files(files_to_process)

    def ingest_files(self, file_paths: List[Path]) -> IngestionResult:
        """Ingest a list of explicit file paths with security and size validation."""
        result = IngestionResult()
        parsed_docs: List[Document] = []

        for fpath in file_paths:
            try:
                # 1. Path traversal security check
                safe_path = resolve_safe_path(target_path=fpath, allowed_root=self.base_dir)
            except SecurityError as sec_err:
                result.errors.append({"file": str(fpath), "error": f"Security violation: {sec_err}"})
                continue
            except Exception as exc:
                result.errors.append({"file": str(fpath), "error": f"Path error: {exc}"})
                continue

            if not safe_path.exists():
                result.errors.append({"file": safe_path.name, "error": "File does not exist"})
                continue

            # 2. Check file size
            file_size = safe_path.stat().st_size
            if file_size > self.MAX_FILE_SIZE_BYTES:
                result.skipped_files.append(
                    f"{safe_path.name}: Exceeds 50MB size limit ({file_size} bytes)"
                )
                continue

            if file_size == 0:
                result.skipped_files.append(f"{safe_path.name}: 0-byte empty file")
                continue

            # 3. Check file extension
            ext = safe_path.suffix.lower()
            if ext not in self.parsers:
                result.skipped_files.append(f"{safe_path.name}: Unsupported extension '{ext}'")
                continue

            parser = self.parsers[ext]
            doc_id = f"doc_{safe_path.stem[:12]}_{uuid.uuid4().hex[:6]}"

            # 4. Parse file with error containment
            try:
                doc = parser.parse(safe_path, doc_id=doc_id)
                parsed_docs.append(doc)
            except EmptyDocumentError:
                result.skipped_files.append(f"{safe_path.name}: Empty document (no text extracted)")
            except CorruptDocumentError as c_err:
                result.errors.append({"file": safe_path.name, "error": str(c_err)})
            except Exception as unk_err:
                result.errors.append({"file": safe_path.name, "error": f"Unexpected parse error: {unk_err}"})

        # 5. Chunk successfully parsed documents
        all_chunks = []
        for doc in parsed_docs:
            chunks = self.chunker.chunk_document(doc)
            all_chunks.extend(chunks)

        result.documents = parsed_docs
        result.chunks = all_chunks
        result.total_docs = len(parsed_docs)
        result.total_chunks = len(all_chunks)

        return result
