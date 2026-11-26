# Plan 11-01 Summary — Backend Additions, Draft Lifecycle & Telemetry

**Phase:** 11 (v1.1 Phase 5: ChatGPT-Style Conversational UI)  
**Plan:** `11-01`  
**Status:** Complete  
**Commit:** `2e94fa4` (`feat(api): add staged clarification draft flow, /knowledge, /optimization, and telemetry fields`)  
**Requirements:** `UI-01`, `UI-03`, `UI-04`, `UI-05`

## Implemented Changes
- `forge/factory/models.py` & `forge/factory/orchestrator.py`: Added `FactoryConfig.clarification_answers` and updated `_run_stage_intake()` to summarize ingested documents (`self.chunks` filenames + count) and apply interactive user `ClarificationAnswer` overrides when supplied.
- `forge/api/models.py`, `forge/api/manager.py`, `forge/api/routes/runs.py`:
  - Implemented `POST /api/runs/clarify` staging uploaded files once under `artifacts/drafts/<draft_id>/` with 3600s TTL expiration (`cleanup_expired_drafts()`), duplicate/extension/size/traversal validation (`_validate_and_read_uploads()`), zero-chunk rejection, strict provider resolution (`503` on outage), and `<= 5` `IntakeInterviewer.generate_questions_async()` questions.
  - Extended `POST /api/runs` to accept `draft_id` + `clarification_answers` JSON (with atomic one-time draft consumption, `409 Conflict` on duplicate submit, `410 Gone` on expired draft, `404` if missing) while preserving backwards-compatible direct `files` upload.
  - Added optional `execution_mode`, `provider`, `model_name`, `llm_calls_count`, `retry_count`, `llm_latency_ms`, `token_usage`, and `fallback_used` fields to `RunSummaryResponse` and `RunStatusResponse` sourced strictly from persisted artifacts.
- `forge/api/routes/artifacts.py`: Added `GET /api/runs/{run_id}/knowledge` (from `ingestion_manifest.json`) and `GET /api/runs/{run_id}/optimization` (from `optimization_history.json`).

## Verification
- `tests/test_api_endpoints.py` + `tests/test_factory_orchestrator.py`: **24 passed, 1 deselected in 4.12s** (live_llm isolated).
- `tests/test_intake.py`: **7 passed in 0.13s**.
- Historical demos (`test_audit_verification.py`, `test_demonstrations.py`): **11 passed in 2.22s**.
- `scripts/scan_secrets.py`: **0 secrets detected**.
