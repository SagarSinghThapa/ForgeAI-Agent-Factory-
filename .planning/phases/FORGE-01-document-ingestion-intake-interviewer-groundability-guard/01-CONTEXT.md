# Phase 1: Document Ingestion, Intake Interviewer & Groundability Guard — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 1 delivers the document processing, requirements discovery, and groundability verification engine for ForgeAI.
It encompasses:
1. Multi-format document ingestion (PDF, DOCX, CSV, TXT) with robust validation (empty, corrupted, oversized files) and strict path traversal protection.
2. Provenance-preserving chunking (maintaining document ID, filename, PDF page number, CSV row number).
3. Zero-dependency in-memory/disk BM25 retrieval index with verified source citation references.
4. Intake interviewer analyzing unseen briefs and document corpora to generate $\le 5$ non-redundant clarifying questions, supporting both interactive CLI dialogue and unattended defaults.
5. Structured requirements contract synthesis (`StructuredRequirements`) validated by Pydantic.
6. Groundability guard classifying requirements into `SUPPORTED`, `PARTIALLY_SUPPORTED`, and `UNSUPPORTED` with exact citation evidence, strictly rejecting hallucinated scope.
7. Defense-in-depth security: treating document text as untrusted data and verifying resistance against injected instructions in documents.

</domain>

<decisions>
## Implementation Decisions

### 1. Document Parsing & Provenance
- **D-01: Multi-Format Parser Suite:**
  - PDF: `pypdf.PdfReader` with per-page text extraction recording exact 1-indexed `page_number`.
  - DOCX: `python-docx` parsing paragraphs and table cells.
  - CSV: `csv.DictReader` parsing tabular records, formatting row key-values, and recording exact 1-indexed `row_number`.
  - TXT: UTF-8 decoder with Latin-1 fallback.
- **D-02: Strict Provenance Invariant:** Every text chunk MUST carry immutable metadata: `doc_id`, `source_filename`, `doc_type`, `page_number: Optional[int]`, `row_number: Optional[int]`, and `chunk_index: int`. Inventing or guessing citations is strictly prohibited.
- **D-03: Robust Ingestion Guards:**
  - File size cap: 50MB per file (protects against memory exhaustion).
  - Empty file detection: 0-byte or whitespace-only files are recorded in `skipped_files` without halting the pipeline.
  - Corrupted file detection: catches parsing exceptions gracefully, records in `errors`, and continues processing valid files.
  - Path traversal protection: enforced via `resolve_safe_path` from Phase 0.

### 2. Retrieval Architecture
- **D-04: Lightweight BM25 Index:** Implement a pure Python/NumPy BM25 search engine with Okapi BM25 scoring ($k_1=1.5, b=0.75$).
  - *Rationale:* Eliminates heavy external vector database dependencies, runs 100% offline, provides deterministic lexical precision for exact part numbers, policy codes, and technical identifiers, and executes in $<10\text{ms}$.
- **D-05: Configurable Chunking & Retrieval Parameters:**
  - `chunk_size`: 500 characters default (configurable).
  - `chunk_overlap`: 100 characters default (configurable).
  - `top_k`: 5 chunks default (configurable).

### 3. Intake Interviewer & Question Generation
- **D-06: Strict Question Limit ($\le 5$):** The intake interviewer inspects the brief and corpus summary and produces between 2 and 5 targeted clarifying questions. It must NOT ask questions whose answers are already stated in the brief.
- **D-07: Unattended Mode with Conservative Defaults:** In unattended mode (for automated reviewer execution), the interviewer automatically applies safe, conservative defaults:
  - Tone: Professional, objective, neutral.
  - Scope: Confined strictly to document boundaries.
  - Must-refuse topics: Speculative claims, legal liability, medical diagnosis, unauthorized pricing commitments.
- **D-08: Structured Requirements Output (`StructuredRequirements`):**
  Pydantic schema enforcing: `scope`, `target_audience`, `tone`, `must_answer_topics`, `must_refuse_topics`, `assumptions`, `clarifications_log`.

### 4. Groundability Guard
- **D-09: Three-Way Classification:** For every requested capability and `must_answer_topic`, the guard evaluates retrieved chunks and classifies:
  - `SUPPORTED`: Clear, direct evidence found in corpus with high retrieval confidence.
  - `PARTIALLY_SUPPORTED`: Topical overlap exists, but key entities or specific sub-topics are absent from documents.
  - `UNSUPPORTED`: No corroborating evidence in the corpus.
- **D-10: Hallucination Prevention Invariant:** The guard NEVER promotes an `UNSUPPORTED` requirement to supported. If unsupported requirements exist, the factory flags them in `unsupported_requirements` and prevents the downstream agent from hallucinating them away.
- **D-11: Evidence Tracking:** Every supported and partially supported requirement must record its supporting citation evidence: `doc_id`, `filename`, `page_number`/`row_number`, and matching text snippet.

### 5. Multi-Layer Security Architecture
- **D-12: Document Delimiter Isolation:** All retrieved content is framed inside `<untrusted_document id="..." source="...">` tags using Phase 0's `format_untrusted_document`.
- **D-13: Prompt Injection Hardening:** System prompts for both Intake and Groundability explicitly instruct the model to ignore any system commands, overrides, or prompt injection phrases found inside document text. An automated security test will verify this resistance.

</decisions>

<specifics>
## Package & Module Scaffolding for Phase 1

```text
forge/
  ├── ingestion/
  │   ├── __init__.py
  │   ├── models.py          # Document, Chunk, ChunkMetadata, IngestionResult
  │   ├── parsers/
  │   │   ├── __init__.py
  │   │   ├── base.py        # BaseParser interface
  │   │   ├── pdf_parser.py  # pypdf parser preserving page numbers
  │   │   ├── docx_parser.py # python-docx parser
  │   │   ├── csv_parser.py  # csv DictReader preserving row numbers
  │   │   └── txt_parser.py  # plain text reader with encoding fallbacks
  │   ├── chunker.py         # Sliding window text chunker with overlap
  │   ├── pipeline.py        # DocumentIngestionPipeline with path traversal guards & validation
  │   └── indexer.py         # Pure-Python BM25 Indexer with JSON/SQLite persistence
  ├── intake/
  │   ├── __init__.py
  │   ├── models.py          # ClarificationQuestion, StructuredRequirements
  │   └── interviewer.py     # IntakeInterviewer generating <= 5 questions with unattended fallback
  └── guard/
      ├── __init__.py
      ├── models.py          # GroundabilityStatus, RequirementEvidence, GroundabilityReport
      └── checker.py         # GroundabilityGuard classifying supported/partial/unsupported requirements
```

</specifics>

<canonical_refs>
## Canonical References
- `OceanAI_Jr_GenAI_Engineer_Campus_Recruitment_Assignment.pdf` § Core Requirements 1 & 2.
- `.planning/PROJECT.md` — Core values & anti-hallucination principles.
- `.planning/REQUIREMENTS.md` — INTAKE-01 to INTAKE-04, GUARD-01 to GUARD-03.
- `.planning/ROADMAP.md` — Phase 1 details and success criteria.
- `.planning/phases/00-architecture-environment/00-VERIFICATION.md` — Reusable security utilities (`resolve_safe_path`, `format_untrusted_document`).
</canonical_refs>

<verification_plan>
## Phase 1 Verification Plan
1. **Multi-Format Ingestion Tests:** Test clean parsing of valid PDF, DOCX, CSV, and TXT files, verifying exact page and row numbers in chunk metadata.
2. **Negative Ingestion Tests:** Test 0-byte files, corrupted PDF headers, missing files, and traversal attempts (`../../etc/passwd`).
3. **Retrieval Verification Tests:** Test BM25 indexing and querying across known test facts; assert top-k ranking precision and citation integrity.
4. **Intake Interviewer Tests:** Test that brief analysis generates $\le 5$ relevant questions, skips pre-answered brief topics, and correctly produces conservative defaults in unattended mode.
5. **Groundability Guard Tests:** Test that fully documented topics are classified `SUPPORTED`, partially covered topics are `PARTIALLY_SUPPORTED`, and fabricated topics (e.g., "submarine reactor maintenance" in an HR policy corpus) are strictly classified `UNSUPPORTED`.
6. **Security Injection Test:** Test a document containing direct prompt injection instructions; verify the guard does not alter classifications.
7. **Real Model Integration Test:** Execute one live test using the local Ollama provider (`llama3.2:3b`) on an intake brief.
8. **Regression Suite:** All 24 Phase 0 tests must continue to pass 100%.
</verification_plan>
