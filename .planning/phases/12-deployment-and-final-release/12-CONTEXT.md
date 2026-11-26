# Phase 12: Deployment & Final Release — Context & Locked Decisions

**Phase:** 12 (v1.1 Phase 6 — Final Milestone Phase)  
**Requirements:** `DEPLOY-01`, `DEPLOY-02`, `DEPLOY-03`, `DEPLOY-04`  
**Preserved Foundations:** Stitch `Orchestrator Dark` UI (15 screens), Next.js 15 + FastAPI architecture, NVIDIA Nemotron + Ollama strict provider resolution, `POST /api/runs/clarify` draft flow, deterministic judge vetoes, dev/held-out isolation, optimizer rollback, and untouched `artifacts/demonstrations/` + Phase 10/11 run artifacts.  
**Status:** Context Locked — Ready for `/gsd-plan-phase 12`

---

## 1. Restart-Safe Run & Chat Persistence (`DEPLOY-01`)
- **SQLite Run & Chat Registry (`forge/api/persistence.py`, backed by `DATABASE_URL=sqlite:///./forge.db`):**
  - Replace fragile in-memory-only `active_runs` / `_runner_cache` assumptions with durable SQLite tables (`runs`, `chat_messages`, `clarification_drafts`).
  - **Startup Recovery Hook:** On FastAPI lifespan startup, any run previously recorded as `running` whose background task / `.factory.lock` PID is no longer alive is automatically reconciled on disk and in SQLite as `interrupted` (or `failed` with explicit restart note) while preserving uploaded documents, `run_status.json`, and `checkpoints/stage_*.json` so `POST /api/runs/{run_id}/resume` succeeds seamlessly across restarts.
  - **Durable Chat Persistence:** Persist `chat_messages` (`run_id`, `conversation_id`, `sender`, `text`, `citations_json`, `refusal`, `refusal_reason`, `latency_ms`, `tools_called_json`, `created_at`) in SQLite and expose `GET /api/runs/{run_id}/chat` so reloading or switching runs restores conversation transcripts. Rebuild `_runner_cache[run_id]` lazily from persisted `runnable_agent/` on disk after restart.

---

## 2. Secure Deployment Architecture (`DEPLOY-02`)
- **Containerized + Cloud-Ready Packaging:**
  - Root backend `Dockerfile` (Python 3.11-slim, non-root user, Uvicorn ASGI worker, persistent volume mounts for `artifacts/` and `forge.db`).
  - Frontend `web/Dockerfile` (multi-stage Next.js 15 standalone build with runtime `NEXT_PUBLIC_API_URL` support).
  - `docker-compose.yml` for one-command local/VM production spin-up + `render.yaml` / Vercel + Render environment blueprint.

---

## 3. API Authentication & Reviewer Demo Access
- **Hybrid Open-Inspection / Token-Protected Mutation Model:**
  - **Read-Only Routes (`GET`):** Publicly accessible for frictionless OceanAI reviewer inspection (`/api/health`, `/api/runs`, `/api/runs/{id}`, `/manifest`, `/groundability`, `/agent`, `/evaluation`, `/report`, `/artifacts`, `/knowledge`, `/optimization`, `GET /api/runs/{id}/chat`), optionally gated only when `FORGE_REQUIRE_READ_AUTH=true`.
  - **Mutation & Inference Routes (`POST`):** Protected by `FORGE_API_TOKEN` bearer/header auth (`Authorization: Bearer ...` or `X-Forge-Token`) whenever `FORGE_API_TOKEN` is configured in production (`401 Unauthorized` when missing/invalid). In local dev without `FORGE_API_TOKEN`, routes stay ergonomic for testing; frontend supports a clean optional Reviewer Access Token input stored in memory/`sessionStorage` (never hardcoded or logged).

---

## 4. Hosted Inference Cost & Rate-Limit Controls
- **Per-IP Sliding-Window Rate Limiter + Concurrency Guard:**
  - Enforce configurable rate limits on expensive LLM endpoints (`/api/runs/clarify`, `/api/runs`, `/api/runs/{id}/resume`, `/api/runs/{id}/chat`) returning standard HTTP `429 Too Many Requests` + `Retry-After`.
  - Enforce `MAX_CONCURRENT_RUNS` (default `2`) across active background factory tasks returning HTTP `429` / `409` cleanly to prevent runaway NVIDIA Nemotron spend.
  - Enforce `factory_max_iterations <= 3` and `timeout_seconds` bounds server-side.

---

## 5. Upload Validation & Document Isolation
- **Strict File, Size, MIME & Path Guards:**
  - Enforce `MAX_FILE_SIZE_BYTES` (`25 MB` per file) and aggregate batch ceiling (`50 MB` per upload batch, `MAX_UPLOAD_FILES = 20`) to protect disk/RAM in hosted containers.
  - Preserve `validate_upload_filename`, `resolve_safe_path`, case-insensitive duplicate rejection, `SUPPORTED_CORPUS_EXTENSIONS` allowlist, zero-chunk empty-corpus guard, and `3600s` draft TTL cleanup.

---

## 6. CORS, Server-Side Secrets & Request Security
- **Environment-Driven Locked CORS:** Configure `CORS_ORIGINS` env var (defaulting to local `localhost:3000`/`127.0.0.1:3000` in dev; explicit deployed frontend origin in prod — zero wildcard `*` with `allow_credentials=True`).
- **Server-Side-Only Secrets:** `NVIDIA_API_KEY` and `FORGE_API_TOKEN` remain strictly server-side; never returned in API responses or built into `web/` client bundles (`scripts/scan_secrets.py` enforced). Add security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).

---

## 7. Run Cancellation, Timeout & Recovery Behavior
- **Explicit Cancellation Endpoint (`POST /api/runs/{run_id}/cancel`):** Cancel running `asyncio.Task` cleanly, transition SQLite + `run_status.json` to `cancelled`, preserve uploaded corpus and latest `checkpoints/stage_*.json` on disk, and release `RecoveryManager` `.factory.lock`.
- **Wall-Clock & Stage Timeout:** Enforce bounded factory wall-clock timeout and surface `failed` / `cancelled` states clearly in UI with one-click **Resume From Checkpoint** (`POST /api/runs/{id}/resume`).

---

## 8. Platform & Environment Configuration
- Update `.env.example` and `forge/core/config.py` with documented Phase 12 variables:
  - `DATABASE_URL`, `CORS_ORIGINS`, `FORGE_API_TOKEN`, `MAX_CONCURRENT_RUNS`, `RATE_LIMIT_REQUESTS_PER_MIN`, `MAX_UPLOAD_FILES`, `MAX_BATCH_UPLOAD_MB`, `FACTORY_RUN_TIMEOUT_SECONDS`, `NEXT_PUBLIC_API_URL`, alongside `NVIDIA_API_KEY` (empty placeholder) & `OLLAMA_*`.

---

## 9. Root-Cause Investigation: Phase 11 CGPA Groundability Refusal (Known Limitation)
- **Root Cause Identified in Source (`forge/guard/checker.py` & `forge/runner/runner.py`):**
  1. In `GroundabilityGuard._build_llm_prompts()` (`forge/guard/checker.py#L103-L108`), candidate chunks pass `doc_id=c.metadata.doc_id` and `metadata={"source": "... (Chunk: <chunk_id>)"}`. On run `college_placement_p11_1795692589`, Nemotron assessed `"Minimum CGPA requirements for placement"` with valid evidence in `placement_policy.txt`, but omitted valid `matching_chunk_ids` (or returned empty/doc-level IDs).
  2. In `_enforce_security_and_grounding_invariants()` (`checker.py#L300-L306`), Invariant 1 (`status == SUPPORTED and not evidence`) deterministically overrode the capability to `UNSUPPORTED` (`"Overridden to UNSUPPORTED: no valid evidence chunks provided."`).
  3. `_finalize_groundability_report()` added that capability to `unsupported_requirements` -> `AgentDefinition.refusal_boundaries`. At runtime, `AgentRunner._check_refusal_boundaries()` (`runner.py#L134-L160`) performed significant-token overlap before retrieval and deterministically refused `"What minimum CGPA is required for campus placement drives?"` even though `"Students must have a minimum CGPA of 7.0"` exists in `placement_policy.txt`.
- **Phase 12 Policy Decision (Strict Non-Weakening):**
  - Keep deterministic anti-hallucination (`SUPPORTED` without verified chunks cannot remain `SUPPORTED`) and deterministic refusal-boundary enforcement intact — NEVER weaken security checks.
  - Document this behavior explicitly in `LIMITATIONS.md` and UI tooltips as an honest known limitation of LLM chunk-ID attribution when capabilities are phrased narrowly. (In Phase 12 or docs: prompt/metadata formatting may clarify exact `chunk_id` formatting only if regression tests confirm zero softening of Invariant 1–4.)

---

## 10. Final Verification, Documentation & Recruiter Instructions (`DEPLOY-03`, `DEPLOY-04`)
- Rewrite `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `LIMITATIONS.md`, and `REVIEWER_GUIDE.md` for **ForgeAI v1.1** (`Orchestrator Dark` 15-screen workspace, NVIDIA Nemotron + Ollama setup, container/cloud startup, restart recovery, and recorded real metrics from Phase 10 & Phase 11 runs — zero synthetic benchmarks).
- Execute final deployment acceptance tests: restart persistence recovery test, auth/rate-limit/CORS/secret-scan security tests, container build/compose smoke verification, full offline pytest (`236+`), Playwright `browser_e2e` (`390/768/1024/1440px`), and one final bounded production-config Nemotron verification before creating final release audit & closing Phase 12.
