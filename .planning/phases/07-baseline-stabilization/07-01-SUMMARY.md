# Phase 7, Plan 07-01 Summary: Ingestion Safety & Parser Parity

**Completed:** 2026-11-25
**Commit:** `56e4a0a` (`fix(ingestion): enforce upload-parser extension parity, safe structured-text parsers, and zero-chunk guard`)
**Requirements:** `BASE-01`, `BASE-02`, `BASE-03`

## Changes Implemented

1. **Preserved `SameFileError` & Upload Security Fixes**
   - Retained `AgentFactoryOrchestrator._is_same_file`, `_sha256_file`, `resolve_safe_path` symlink checks, and destination non-overwrite protection (`FileExistsError` on differing content) in `forge/factory/orchestrator.py`, along with same-file `SYNTHESIS_PROMPT.md` copy skip in `_run_stage_packaging`.
   - Retained `validate_upload_filename`, single-write upload persistence, duplicate filename rejection, existing-run rejection, concurrency guard, `stage_telemetries` reporting fix, and tracked `resume_run` lifecycle in `forge/api/manager.py`.

2. **Passive Structured-Text Parsers & Shared Extension Registry**
   - Created `forge/ingestion/parsers/text_variants.py` with `MarkdownParser` (`.md`), `LogTextParser` (`.log`), `JSONTextParser` (`.json`), and `YAMLTextParser` (`.yaml`, `.yml`), sharing `_read_decoded_text` encoding detection and treating uploaded contents strictly as passive untrusted text (`json.loads`, `yaml.safe_load` only — never `yaml.load` or execution).
   - Exported all four parsers from `forge/ingestion/parsers/__init__.py`.
   - Defined canonical `SUPPORTED_CORPUS_EXTENSIONS` (`{".pdf", ".docx", ".csv", ".txt", ".md", ".json", ".log", ".yaml", ".yml"}`) in `forge/ingestion/pipeline.py`, registered every extension in `DocumentIngestionPipeline.parsers`, and sorted `safe_dir.rglob("*")` deterministically.
   - Replaced the duplicated hardcoded extension set in `forge/api/routes/runs.py` with `ALLOWED_EXTENSIONS = set(SUPPORTED_CORPUS_EXTENSIONS)`.

3. **Zero-Chunk Corpus Guard & Regression Tests**
   - Updated `AgentFactoryOrchestrator._run_stage_ingestion` to raise an explicit `ValueError` summarizing `skipped_files` and `errors` if `not self.chunks or ingestion.total_docs == 0`.
   - Added positive and negative parser/security tests in `tests/test_ingestion.py` (covering `.md`, `.json`, `.yaml`, `.yml`, `.log`, malformed JSON, unsafe YAML `!!python/object/apply`, and null-only YAML) and `tests/test_new_run_ingestion_safety.py` (registry parity, HTTP 400 for `.exe`/`.py`, zero-chunk corpus refusal, and end-to-end variant upload ingestion).

## Verification

- `.\.venv\Scripts\pytest.exe tests/test_ingestion.py tests/test_new_run_ingestion_safety.py tests/test_core_security.py tests/test_factory_orchestrator.py tests/test_factory_resilience.py -v --timeout=30` → **38 passed** (0 failed, 0 skipped).
