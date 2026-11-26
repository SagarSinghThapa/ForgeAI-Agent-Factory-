# Phase 12 Discussion Log

**Date:** 2026-11-26  
**Topic:** Phase 12 — Deployment & Final Release

## Decisions Locked
1. **Deployment Packaging:** Containerized + cloud-ready (`Dockerfile` backend, `web/Dockerfile` frontend, `docker-compose.yml`, plus Render/Vercel config templates) alongside native local Uvicorn/Next.js startup.
2. **Restart-Safe Persistence:** SQLite registry (`forge.db` via `forge/api/persistence.py`) + disk checkpoints (`checkpoints/stage_*.json`, `runnable_agent/`) for runs, drafts, interrupted-run recovery on startup, and persisted multi-turn chat transcripts (`GET`/`POST /api/runs/{id}/chat`).
3. **Auth & Cost Controls:** Public read-only inspection for demos/runs + optional `FORGE_API_TOKEN` bearer protection on mutation/LLM routes + per-IP sliding-window rate limiter + `MAX_CONCURRENT_RUNS` cap + `POST /api/runs/{id}/cancel`.
4. **CGPA Groundability Investigation:** Confirmed root cause in `forge/guard/checker.py` Invariant 1 (`SUPPORTED` without valid `matching_chunk_ids` downgraded to `UNSUPPORTED`) feeding `AgentRunner._check_refusal_boundaries()`. Preserved deterministic invariants without weakening and scheduled honest documentation in `LIMITATIONS.md` + release docs.
