# Plan 12-01 Summary — Restart-Safe SQLite Persistence, Cancel & Persistent Chat

**Phase:** 12 (v1.1 Phase 6: Deployment & Final Release)  
**Plan:** `12-01`  
**Status:** Complete  
**Commit:** `64dc791` (`feat(persistence): add SQLite restart recovery, cancel endpoint, and persistent chat history`)  
**Requirements:** `DEPLOY-01`

## Implemented Changes
- **SQLite Persistence Store (`forge/api/persistence.py`):** Added durable WAL-mode SQLite persistence (`runs`, `clarification_drafts`, `chat_messages`, and `run_events`) with single-writer thread serialization and startup recovery reconciling interrupted `running`/`queued` runs.
- **Run Lifecycle & Cancellation (`forge/api/manager.py`, `forge/api/models.py`, `forge/api/routes/runs.py`):** Wired `RunManager` to persist runs, clarification drafts, SSE/replay events, and stage progress; added `POST /api/runs/{run_id}/cancel` with race-condition locks and cooperative cancellation alongside checkpointed `POST /api/runs/{run_id}/resume`.
- **Persistent Chat History (`forge/api/routes/chat.py`, `forge/api/app.py`):** Added `GET /api/runs/{run_id}/chat` and persisted user/assistant turns (with verified citations, refusal status, and latency metadata) keyed by `(run_id, conversation_id)`.
- **Frontend Hydration & Cancel Controls (`web/src/lib/api.ts`, `web/src/app/page.tsx`, `web/src/components/chat/agent-chat-pane.tsx`, `web/src/components/runs/pipeline-progress.tsx`):** Added API client helpers, restored active chat conversations on page reload/run selection, and added in-flight cancel action wiring.
- **Persistence Tests (`tests/test_api_persistence.py`):** Added automated unit and API tests covering restart recovery, expired/single-use clarification drafts, cancellation races, and multi-turn chat persistence.

## Verification
- `.\.venv\Scripts\pytest.exe tests/test_api_persistence.py tests/test_api_endpoints.py -v --timeout=60`: **22 passed in 1.43s**.
- Real local FastAPI process restart check (`uvicorn` killed and restarted on `127.0.0.1:8000`): verified `GET /api/runs/demo_a_hr_policy/chat?conversation_id=phase12_restart_probe` returned all **2 persisted messages** (`user` + `assistant` with `doc_annual_leave_70a934_c0000` citation).
- `tsc`, `eslint`, `next build`, and `scripts/scan_secrets.py` passed (`0` secrets detected).
