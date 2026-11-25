---
status: resolved
trigger: "New run 'college_placement_assistant' failed at INITIALIZING (0/9) with SameFileError: WindowsPath('D:/forge ai/artifacts/runs/college_placement_assistant/documents/internship_rules.txt') and WindowsPath('...') are the same file."
created: "2026-11-25T01:22:00+05:30"
updated: "2026-11-25T01:38:00+05:30"
---

# Debug Session: new-run-samefile-error

## Symptoms
- **Observed Status**: `FAILED — INITIALIZING (0/9)`
- **Run ID**: `college_placement_assistant`
- **Exact Error**: `WindowsPath('D:/forge ai/artifacts/runs/college_placement_assistant/documents/internship_rules.txt') and WindowsPath('D:/forge ai/artifacts/runs/college_placement_assistant/documents/internship_rules.txt') are the same file`
- **Trigger**: User uploaded 3 `.txt` files (`internship_rules.txt`, `offer_guidelines.txt`, `placement_policy.txt`) via Next.js New Agent Run launcher (`RunLauncher` -> `POST /api/runs`).

## Complete Path Trace & Root Cause Analysis

1. **Frontend Upload**: `web/src/components/runs/run-launcher.tsx` sends `multipart/form-data` (`brief`, `run_id`, `files[]`) to `POST /api/runs`.
2. **FastAPI Endpoint**: `forge/api/routes/runs.py` (`create_run`) validates extensions and sizes, reads file bytes into `validated_documents`, and calls `execution_manager.start_run(...)`.
3. **RunExecutionManager**: `forge/api/manager.py` (`start_run`) creates `run_dir = RUNS_DIR / clean_id` and `docs_dir = run_dir / "documents"`, writes uploaded bytes directly into `docs_dir / safe_filename`, and instantiates `FactoryConfig(documents_dir=docs_dir, output_dir=run_dir, ...)`.
4. **AgentFactoryOrchestrator**: `forge/factory/orchestrator.py` (`_run_stage_ingestion`) called `shutil.copy2(item, doc_dest / item.name)` unconditionally where `doc_dest = self.output_dir / "documents"`. Because `documents_dir` already resolved to `run_dir / "documents"`, source and destination pointed to the identical file on disk, raising `shutil.SameFileError`.
5. **Secondary Defects Found During Trace**:
   - `_run_stage_packaging` (`orchestrator.py`) copied `SYNTHESIS_PROMPT.md` without a same-file guard.
   - `RunExecutionManager.get_run_status` (`manager.py`) read `orchestrator.telemetry` instead of `orchestrator.stage_telemetries`, freezing live progress at `INITIALIZING (0/9)`.
   - `start_run` / `create_run` did not block path traversal sequences in filenames, duplicate upload filenames, or silent overwrites of existing run directories/files.
   - `POST /api/runs/{run_id}/resume` launched `orchestrator.resume()` outside `execution_manager` tracking.

## Minimal Safe Fixes Applied

1. **`forge/factory/orchestrator.py`**:
   - Added `_is_same_file()` (comparing `os.path.samefile` and resolved paths) and `_sha256_file()`.
   - Updated `_run_stage_ingestion()` to validate `documents_dir`, resolve source and destination via `resolve_safe_path()` (preserving symlink and traversal protections), skip same-file copies idempotently, skip identical SHA-256 files idempotently on resume, and raise `FileExistsError` if a destination file already exists with differing content.
   - Guarded `SYNTHESIS_PROMPT.md` copy in `_run_stage_packaging()` with `_is_same_file()` and existence checks.
2. **`forge/api/manager.py`**:
   - Added `validate_upload_filename()` blocking null bytes, drive prefixes, absolute paths, and `..` traversal segments with `SecurityViolationError`.
   - Updated `start_run()` to atomically pre-validate filenames, reject case-insensitive duplicate filenames (`ValueError`), enforce run concurrency locks (`ConcurrencyError`), prevent overwriting existing run directories/files (`FileExistsError`), and persist uploads once into `run_dir/documents`.
   - Fixed `get_run_status()` to read `orchestrator.stage_telemetries` for accurate live stage progress.
   - Added managed `resume_run()` and `_launch_orchestrator_task()` lifecycle tracking.
3. **`forge/api/routes/runs.py`**:
   - Enforced `validate_upload_filename()` and duplicate filename checks in `create_run`, mapping validation/security errors to HTTP 400 and concurrency/conflict errors to HTTP 409.
   - Delegated `resume_run()` to `execution_manager.resume_run()`.
4. **`tests/test_new_run_ingestion_safety.py`** & **`tests/test_ui_readiness_badges.py`**:
   - Added 10 comprehensive regression tests covering same-file ingestion, overwrite protection, duplicate filenames, traversal/symlink protection, concurrency isolation, interrupted resume, and corrupted/missing inputs.
   - Updated artifact-count table test to validate `>= 40` on the 3 demonstration rows and `>= 0` across user/failed runs.

## Verification Evidence

- **Before Fix**: `pytest tests/test_new_run_ingestion_safety.py` failed 8/8 with `shutil.SameFileError` and missing guards.
- **After Fix**:
  - `pytest tests/test_new_run_ingestion_safety.py -v`: **10/10 PASSED** (2.34s).
  - Real Playwright E2E New Run (`college_placement_verified_1795550580` via `http://localhost:3000` launcher with the exact brief + 3 TXT files): **PASSED** — progressed through all 9 stages (`ingestion` -> `packaging`), indexed 3/3 documents (3 chunks), achieved 95.0% dev pass rate and 100.0% held-out pass rate (`ready_for_deployment`), 0 browser console/page errors, clean Next.js dev overlay (`badgeError: 'false'`).
  - `pytest tests/test_ui_readiness_badges.py tests/test_ui_eval_accordion_error.py tests/test_ui_chat_live.py -v`: **7/7 PASSED** (19.30s).
  - Offline Python suite: **207/207 PASSED** (81.63s).
  - Frontend checks: `npx tsc --noEmit` (0 errors), `npm run lint` (0 warnings/errors), `npm run build` (compiled cleanly).
  - Secret scan (`scripts/scan_secrets.py`): **0 secrets detected**.
  - Historical `demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic` remain untouched.
