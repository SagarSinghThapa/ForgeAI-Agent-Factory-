# Phase 7 (v1.1 Phase 1): Baseline Stabilization — Context

**Gathered:** 2026-11-25  
**Status:** Ready for planning (`/gsd-plan-phase 7`)

<domain>
## Phase Boundary

Phase 7 establishes a clean, secure, reproducible Git baseline before NVIDIA Nemotron integration (`Phase 8`) and async factory provider wiring (`Phase 9`):
1. Verify, harden, and commit the existing `SameFileError` and upload-security fixes (`forge/api/manager.py`, `forge/api/routes/runs.py`, `forge/factory/orchestrator.py`).
2. Resolve the mismatch between accepted upload formats (`ALLOWED_EXTENSIONS`) and registered document parsers (`DocumentIngestionPipeline.parsers`).
3. Isolate fast offline unit/API contract tests from slow live-inference (`Ollama`/`Nemotron`) and Playwright browser (`browser_e2e`) suites.
4. Preserve all historical demonstration datasets (`demo_a_hr_policy`, `demo_b_maritime_spares`, `demo_c_healthcare_clinic`) and v1.0 scores unchanged.
5. Clean root scratch probe scripts (`verify_nemotron.py`, `debug_nemotron_raw.py`), ignore runtime `artifacts/runs/` outputs cleanly, pass secret scanning, and produce focused local Git commits.

</domain>

<decisions>
## Implementation Decisions

### 1. Same-File Ingestion & Upload Security Preservation
- **D-01 (Single Staging Path & Idempotency):** `RunExecutionManager.start_run()` writes uploaded documents once directly into `artifacts/runs/<run_id>/documents/`. `AgentFactoryOrchestrator._run_stage_ingestion()` resolves source and destination via `resolve_safe_path()`, compares identity with `_is_same_file()` (`os.path.samefile` + resolved equality), skips already-staged files idempotently, skips matching SHA-256 duplicates on retry, and raises `FileExistsError` if differing content exists at destination (never broadly catching `shutil.SameFileError` and never silently overwriting).
- **D-02 (Fail-Closed Upload Guards):** `validate_upload_filename()` rejects null bytes, absolute paths, Windows drive letters, and `..` traversal sequences (`SecurityViolationError` -> HTTP 400). `start_run()` pre-validates duplicate case-insensitive filenames (`ValueError` -> HTTP 400), active concurrency collisions (`ConcurrencyError` -> HTTP 409), and existing run directory collisions (`FileExistsError` -> HTTP 409) before writing any file to disk.
- **D-03 (Symlink Protection & Resume Tracking):** `_run_stage_ingestion()` enforces `resolve_safe_path()` against `src_dir` before reading any entry, blocking symlink escapes. `resume_run()` runs via `RunExecutionManager._launch_orchestrator_task()` with `stage_telemetries` live tracking.

### 2. Upload Extension & Ingestion Parser Parity (`BASE-02`)
- **D-04 (Single Source of Truth):** Eliminate divergence between `forge/api/routes/runs.py:ALLOWED_EXTENSIONS` (`{".txt", ".md", ".csv", ".json", ".pdf", ".docx", ".log", ".yaml", ".yml"}`) and `forge/ingestion/pipeline.py` (`{".pdf", ".docx", ".csv", ".txt"}`).
- **D-05 (Parser Registration):** Support `.md`, `.json`, `.log`, `.yaml`, and `.yml` via safe UTF-8/encoding-resilient text parsing (e.g., `TXTParser` / `PlainTextParser` preserving accurate `doc_type` or extension metadata) OR align `ALLOWED_EXTENSIONS` directly from `DocumentIngestionPipeline.SUPPORTED_EXTENSIONS` so every accepted HTTP upload format is guaranteed to be parsed and indexed, never silently skipped.
- **D-06 (Zero-Chunk Guard):** Verify that if an uploaded corpus yields `total_docs == 0` or `total_chunks == 0` (e.g., all empty or corrupted files), Stage 1 fails cleanly with an explicit actionable error rather than advancing into empty intake/evaluation.

### 3. Test Infrastructure Isolation (`BASE-04`)
- **D-07 (Explicit Pytest Markers):** Register `live_llm` and `browser_e2e` markers in `pyproject.toml`. Fast offline verification runs cleanly via `pytest -m "not live_llm and not browser_e2e"` in under 30 seconds without touching external model daemons.
- **D-08 (Mock LLM Injection for API Contract Tests):** Update `tests/test_api_endpoints.py::test_api_live_agent_chat_grounded` and `tests/test_frontend_integration.py::test_frontend_can_consume_real_backend` to `monkeypatch` `forge.api.routes.chat.get_active_llm_client` with a deterministic mock `BaseLLMClient` (matching `tests/test_chat_response_quality.py`), ensuring ordinary API contract tests never trigger slow 35s+ CPU Ollama turns.
- **D-09 (Sequential Live & Browser Runs):** Live provider tests (`@pytest.mark.live_llm`) run sequentially with explicit `--timeout=180` / `--timeout=300` bounds; browser tests (`@pytest.mark.browser_e2e`) run explicitly when `:3000` and `:8000` are active. All suites report `PASS`, `FAIL`, `SKIPPED`, and `BLOCKED` separately without weakening assertions.

### 4. Repository Hygiene & Historical Preservation (`BASE-01`, `BASE-03`, `BASE-05`)
- **D-10 (Demonstration Immutability):** `artifacts/demonstrations/demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic` must show zero Git changes and pass `test_audit_verification.py` and `test_demonstrations.py` (100% SHA-256 match).
- **D-11 (Scratch Cleanup & Runtime Artifact Gitignore):** Remove unorganized root scratch files (`verify_nemotron.py`, `debug_nemotron_raw.py` — formal Nemotron verification belongs in Phase 8 tests/scripts) and add `artifacts/runs/` to `.gitignore` so live local runs (like `college_placement_assistant` and `college_placement_verified_*`) remain intact on disk without polluting Git working tree cleanliness.
- **D-12 (Focused Local Commits Only):** Commit stabilized Phase 7 changes locally in focused commits after running `scripts/scan_secrets.py` (0 secrets) and verifying all blocking gates; do not push or deploy.

</decisions>

<risks>
## Phase 7 Implementation Risks

1. **Test Contract Coupling:** `test_ingestion.py` or `test_frontend_integration.py` may assert specific `doc_type` values (`"txt"`) or error messages when unsupported files are skipped — verify existing tests when adding `.md`/`.json`/`.log`/`.yaml`/`.yml` parser parity.
2. **Stale Dev Server Cache During Browser Verification:** Running `npm run build` mutates `web/.next/` and invalidates any running `next dev` instance on port `3000`. Always restart `next dev` before executing browser upload verification.
3. **Ignoring `artifacts/runs/` vs Evidence Retention:** Adding `artifacts/runs/` to `.gitignore` preserves local directories (`college_placement_assistant` and `college_placement_verified_*`) on disk; confirm `artifacts/debug_screenshots/` and `artifacts/demonstrations/` remain tracked.
4. **Live Server Port Contention:** Before running Playwright upload checks, check ports `3000` and `8000` for stale background listeners left from prior runs.

</risks>

<canonical_refs>
## Canonical References

**Downstream planning & execution agents MUST read:**
- `.planning/PROJECT.md`
- `.planning/REQUIREMENTS.md` (`BASE-01..05`)
- `.planning/ROADMAP.md` (`Phase 7 / v1.1 Phase 1`)
- `.planning/codebase/TESTING.md` & `.planning/codebase/CONCERNS.md`
- `.planning/debug/new-run-samefile-error.md`
- `forge/api/manager.py`, `forge/api/routes/runs.py`, `forge/factory/orchestrator.py`
- `forge/ingestion/pipeline.py`, `forge/ingestion/parsers/txt_parser.py`
- `tests/test_new_run_ingestion_safety.py`, `tests/test_api_endpoints.py`, `tests/test_frontend_integration.py`

</canonical_refs>
