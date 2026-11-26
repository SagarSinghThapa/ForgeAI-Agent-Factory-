# ForgeAI Security Architecture & Deployment Hardening

> **Defensive Engineering, Access Isolation & Container Security**  
> Formal Security Reference for ForgeAI v1.1 (`OceanAI Campus Recruitment 2026`)

---

## 1. Threat Model & Security Posture

ForgeAI ingests untrusted user documents and prompts while coordinating hosted (`NVIDIA Nemotron`) and local (`Ollama`) model calls. Controls are enforced deterministically at FastAPI route, ingestion, persistence, tool-gateway, and container boundaries — independent of LLM behavior.

---

## 2. Implemented Defense Controls

### 2.1 Private Run Isolation & Fail-Closed Authentication (`forge/api/security.py`)
- **Public Demonstrations vs Private Runs:** When `FORGE_API_TOKEN` is configured (or `FORGE_REQUIRE_AUTH=true`), anonymous callers may read **only** `/api/health` and explicitly committed demonstration artifacts (`artifacts/demonstrations/*` via `is_public_demo_run()`).
- **Private Run & Chat Protection:** Custom/private runs (`artifacts/runs/*`), uploaded corpus indices (`/knowledge`), agent blueprints, evaluation traces, optimization histories, chat transcripts (`GET`/`POST /api/runs/{id}/chat`), and all mutation routes (`/clarify`, `/runs`, `/resume`, `/cancel`) require constant-time `Authorization: Bearer <token>` or `X-Forge-Token` verification (`401 Unauthorized` otherwise).
- **Fail-Closed Misconfiguration:** Setting `FORGE_REQUIRE_AUTH=true` with an empty `FORGE_API_TOKEN` raises `HTTP 503` instead of falling back to open access.

### 2.2 Cost Controls, Rate Limiting & Timeouts (`forge/api/security.py`, `forge/api/manager.py`)
- **Sliding-Window Per-IP Rate Limiter:** Enforces `RATE_LIMIT_REQUESTS_PER_MIN` on `/clarify`, `/runs`, `/resume`, and `/chat`, returning `HTTP 429` + `Retry-After`.
- **Bounded Concurrency & Timeouts:** `MAX_CONCURRENT_RUNS` (default `2`) prevents parallel hosted build floods; background pipeline execution is bounded by `FACTORY_RUN_TIMEOUT_SECONDS` (default `600s`).
- **One-Time Staged Drafts:** `POST /api/runs/clarify` drafts carry `3600s` TTL expiration (`410 Gone` + cleanup) and atomic SQLite/manifest consumption blocking double submission (`409 Conflict`).

### 2.3 Upload, Path Traversal & Untrusted Data Defenses
- **Batch & File Validation:** `_validate_and_read_uploads()` enforces `MAX_UPLOAD_FILES`, `MAX_BATCH_UPLOAD_MB`, `25 MB` per-file cap, case-insensitive duplicate rejection, and `SUPPORTED_CORPUS_EXTENSIONS` allowlisting.
- **Path Sanitization:** `validate_upload_filename()` and `resolve_safe_path()` reject null bytes, drive prefixes, absolute paths, and `..` traversal.
- **Untrusted Context Isolation:** Prompt inputs from corpus chunks are escaped inside `<untrusted_document>` boundaries (`format_untrusted_document`).

### 2.4 CORS, HTTP Security Headers & Non-Root Containers
- **Strict CORS (`forge/api/app.py`):** Driven by `CORS_ORIGINS` with explicit method/header allowlists; wildcard `*` is stripped when `allow_credentials=True`.
- **HTTP Response Headers:** All API responses attach `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Cache-Control: no-store`.
- **Non-Root Containers:** Backend (`USER forgeai`) and frontend (`USER nextjs`) run unprivileged with `.env` excluded via `.dockerignore`.

### 2.5 AST Tool Sandboxing & Credential Scrubbing
- **Calculator Sandboxing:** `CalculatorTool` parses expressions strictly via Python `ast` (numeric literals and arithmetic ops only; `ast.Call` / `ast.Name` raise `ValueError`).
- **Secret Scrubbing & Server-Side Keys:** `NVIDIA_API_KEY` and `FORGE_API_TOKEN` never leave the backend container/process; `scrub_secrets()` masks `nvapi-`, `Bearer`, `X-Forge-Token`, and `api_key=` tokens across logs and HTTP error details, enforced in CI via `scripts/scan_secrets.py`.

---

## 3. Automated Security Verification

```bash
pytest tests/test_api_security.py tests/test_core_security.py tests/test_api_persistence.py -v
python scripts/scan_secrets.py
```
