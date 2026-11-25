# Code Conventions & Standards

**Mapped:** 2026-11-25

---

## 1. Python Backend Conventions

- **Typing & Schemas:** Pydantic v2 `BaseModel` everywhere for artifacts, configs, API contracts, and structured LLM outputs (`model_dump_json(indent=2)`, `model_validate_json()`).
- **Async Execution:** FastAPI routes, `BaseLLMClient.complete()`, `AgentRunner.run_turn()`, `EvaluationHarness`, `HybridJudge`, `OptimizationLoop`, and `AgentFactoryOrchestrator` lifecycle stages are `async`.
- **Exception Taxonomy (`forge/core/errors.py`):** Explicit domain exceptions (`ValidationError`, `SecurityViolationError`/`SecurityError`, `ConcurrencyError`, `TimeoutError`, `StateMachineError`) and LLM exceptions (`LLMProviderError`, `ProviderConnectionError`, `ProviderTimeoutError`, `ProviderRateLimitError`, `ProviderSchemaError` in `forge/core/llm/base.py`).
- **Logging & Secret Scrubbing (`forge/core/logging.py`):** `StructuredLogger` / `get_logger` formats JSON logs and scrubs API keys (`nvapi-*`, bearer tokens) via `scrub_secrets()`.
- **Security Guards (`forge/core/security/`):**
  - `resolve_safe_path(target_path, allowed_root)` enforced for ingestion, tool file reads, and run directory creation.
  - `validate_upload_filename()` enforces upload path traversal blocking (`..`, drive prefixes, null bytes).
  - `format_untrusted_document()` wraps retrieved evidence in `<untrusted_document>` delimiters against prompt injection.
  - `redos_guard.py` prevents catastrophic backtracking in regexes.

---

## 2. Frontend Conventions (`web/`)

- **Client-Side Dashboard:** Components under `web/src/components/` use `"use client"`, React 19 hooks (`useState`, `useEffect`, `useCallback`), and Tailwind CSS dark navy/marine theme classes.
- **React 19 Safety Rules:**
  - Never pass raw JSON objects (e.g., `ExpectedFact` `{statement, is_negative, critical_keywords}`) as JSX children; normalize to strings explicitly.
  - Escape literal quotes in JSX prose (`&apos;`, `&quot;`) to keep `npm run lint` (`react/no-unescaped-entities`) at zero warnings.
- **UI Honesty Rules:**
  - Readiness badges (`getVerdictBadge` in `run-history-table.tsx`) must strictly reflect persisted `readiness_verdict`, never derived from `dev_pass_rate` or `artifacts_count`.
  - Latency badges render `ms` for `<1000ms` and `s` (`toFixed(2)`) for `>=1000ms` (`agent-chat-pane.tsx`).

---

## 3. Git & Artifact Discipline

- **Historical Demonstration Immutability:** `artifacts/demonstrations/demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic` (including SHA-256 `manifest.json` and frozen `evaluation_dataset.json`) must never be altered or re-scored retroactively.
- **Zero-Secret Policy:** API keys live strictly in `.env` (gitignored); `.env.example` holds empty placeholders; `scripts/scan_secrets.py` gates commits.
