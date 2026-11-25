# Phase 9, Plan 09-03 Summary: Telemetry, Honest Reporting & Verification

**Completed:** 2026-11-25
**Requirements:** `FACT-01`, `FACT-02`, `FACT-03`, `FACT-04`, `FACT-05`, `FACT-06`

## Changes Implemented

1. **Per-Stage & Run-Level Telemetry (Resume-Safe)**
   - Extended `FactoryRunManifest` (`forge/factory/models.py`) and `QualityReport` (`forge/reporter/models.py`) with backward-compatible fields: `execution_mode`, `provider`, `model_name`, `llm_calls_count`, `retry_count`, `llm_latency_ms`, `token_usage`, and `fallback_used`.
   - Added `_snapshot_llm_telemetry()`, `_compute_telemetry_delta()`, and stage-deduplicated `_aggregate_run_llm_telemetry()` in `forge/factory/orchestrator.py` so `INTAKE`, `GROUNDABILITY`, `CRITIC_OPTIMIZATION`, and `HELD_OUT_VALIDATION` record exact per-stage LLM call/token/latency deltas without double-counting on checkpoint resume.

2. **Honest Readiness Gating in `HonestReporter`**
   - Updated `HonestReporter.generate_report()`, `_determine_verdict()`, and `export_markdown()` in `forge/reporter/reporter.py` to forbid `ReadinessVerdict.READY_FOR_DEPLOYMENT` for `deterministic_only` or `mixed_fallback` runs, capping them at `NEEDS_HUMAN_REVIEW` with explicit disclosure and telemetry tables.
   - Added telemetry resume tests, deterministic/fallback verdict gating tests, and live Nemotron factory-stage smoke test in `tests/test_honest_reporter.py` and `tests/test_factory_orchestrator.py`, plus deterministic Playwright wait fixes in `tests/test_ui_chat_live.py` and `tests/test_ui_readiness_badges.py`.

## Verification

- Full offline regression (`-m "not live_llm and not browser_e2e"`): **229 passed, 14 deselected** (20.24s).
- Live Nemotron factory smoke (`test_live_nemotron_factory_stages_smoke`): **1 passed** (10.86s, `calls=4`, `latency_ms=9847.45`, `prompt_tokens=1456`, `completion_tokens=959`, `reasoning_tokens=0`).
- Live Nemotron provider smoke (`tests/test_llm_providers.py -m live_llm`): **2 passed** (3.45s).
- Historical demo integrity (`test_audit_verification.py`, `test_demonstrations.py`): **11 passed** (0.63s), `artifacts/demonstrations/` clean.
- Browser E2E (`-m browser_e2e`): **7 passed, 236 deselected** (21.07s).
- Secret scan (`scripts/scan_secrets.py`): **0 secrets detected**.
