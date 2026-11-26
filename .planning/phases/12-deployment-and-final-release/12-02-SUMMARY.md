# Plan 12-02 Summary — Private-Run Auth Isolation, Rate Limits, CORS & Secret Hygiene

**Phase:** 12 (v1.1 Phase 6: Deployment & Final Release)  
**Plan:** `12-02`  
**Status:** Complete  
**Commit:** `f340be9` (`feat(security): add private-run isolation, fail-closed auth, rate limits, CORS, and headers`)  
**Requirements:** `DEPLOY-02`

## Implemented Changes
- **Auth & Access Policy (`forge/core/config.py`, `forge/api/security.py`):** Added `FORGE_API_TOKEN`, `FORGE_REQUIRE_AUTH` (fail-closed startup/request guard if enabled without a token), and `FORGE_PUBLIC_DEMO_RUNS` allowlist; protected private run reads, artifact reads, uploads, chat queries, and mutation/LLM routes with bearer authentication while preserving anonymous read-only access to public demonstration artifacts.
- **Rate Limits, Concurrency & Upload Bounds (`forge/api/security.py`, `forge/api/manager.py`, `forge/api/routes/{runs,artifacts,chat}.py`):** Enforced sliding-window per-IP rate limits, `MAX_CONCURRENT_RUNS` cap, upload extension allowlists, and per-file / per-batch size ceilings.
- **CORS, Security Headers & Log Scrubbing (`forge/api/app.py`, `forge/core/logging.py`):** Locked `allow_origins` to configured `FORGE_CORS_ORIGINS`, added strict security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store` on API JSON), and ensured secret/bearer redaction in structured logs.
- **Frontend Auth Token Prompt (`web/src/lib/api.ts`, `web/src/components/navbar.tsx`):** Propagated optional `Authorization: Bearer ...` header via `localStorage`/`sessionStorage` token modal without hardcoding credentials in client bundles.
- **Security Test Suite (`tests/test_api_security.py`):** Added regression tests for fail-closed auth, public demo vs. private run isolation, rate-limit `429`, upload caps, CORS enforcement, security headers, and log redaction.

## Verification
- `.\.venv\Scripts\pytest.exe tests/test_api_security.py tests/test_api_persistence.py tests/test_api_endpoints.py tests/test_core_security.py -v --timeout=60`: **31 passed in 1.65s**.
- `tsc`, `eslint`, `next build`, and `scripts/scan_secrets.py` passed (`0` secrets detected).
