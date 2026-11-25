# Phase 9: Real Model-Assisted Factory - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in `09-CONTEXT.md` — this log preserves the alternatives considered.

**Date:** 2026-11-25
**Phase:** 09-real-model-assisted-factory
**Areas discussed:** UI/API provider defaults, async vs sync Intake/Groundability migration, strict failure vs fallback semantics, honest execution-mode readiness gating

---

## 1. Next.js Run Launcher & API Provider Defaults

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Default Next.js Run Launcher and `POST /api/runs` to NVIDIA Nemotron (`nvidia/nemotron-3.5-lightning-30b-a3b`) while keeping Ollama (`llama3.2:3b`, `qwen2.5:3b`) selectable | ✓ |
| Option 2 | Keep Ollama as the UI default and add NVIDIA Nemotron as an explicit dropdown option | |
| Option 3 | Omit `model_provider` default in UI and let FastAPI resolve from `settings.llm_provider` | |

**User's choice:** Option 1.

---

## 2. Async Migration of `IntakeInterviewer` and `GroundabilityGuard`

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Add native async methods (calling `await llm_client.complete()`) for `AgentFactoryOrchestrator` stages while keeping sync wrappers intact for CLI and existing unit tests | ✓ |
| Option 2 | Convert all `IntakeInterviewer` and `GroundabilityGuard` methods directly to `async def` and migrate all sync unit tests | |
| Option 3 | Keep blocking `.generate()` calls in `IntakeInterviewer` and `GroundabilityGuard` | |

**User's choice:** Option 1.

---

## 3. Provider Unavailability & Mid-Run Failure Semantics

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Fail fast on `start_run`/`resume_run` via `resolve_llm_client(strict=True)` (HTTP 400/503) and raise explicit stage failure on mid-run hosted LLM errors when an LLM-assisted run is requested (never silently substituting deterministic results) | ✓ |
| Option 2 | Fail fast on startup only; allow mid-run deterministic fallback if flagged in telemetry | |
| Option 3 | Allow silent deterministic fallback everywhere and only warn in `quality_report.md` | |

**User's choice:** Option 1.

---

## 4. `HonestReporter` Execution-Mode & Readiness Verdict Gating

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Record `execution_mode` (`model_assisted` vs `deterministic_only` vs `mixed_fallback`) plus `BaseLLMClient` call/token/latency telemetry in `manifest.json` & `quality_report.json`, and forbid `ready_for_deployment` unless `execution_mode == 'model_assisted'` with real LLM calls | ✓ |
| Option 2 | Keep `deterministic_only` runs eligible for `ready_for_deployment` and only add a disclosure line | |
| Option 3 | Block `deterministic_only` runs from completing Reporting/Packaging altogether | |

**User's choice:** Option 1.

---

## Agent's Discretion

- Exact HTTP error code mapping (`400` vs `503`) between missing/invalid provider parameters and unreachable provider endpoints.
- Exact schema field names for stage-level vs run-level telemetry in `QualityReport` / `FactoryManifest` while remaining backward-compatible with existing demo artifact schemas.

## Deferred Ideas

- Full hosted College Placement Assistant evaluation acceptance run (Phase 10).
- ChatGPT-style conversational UI & interactive `<= 5` question clarification flow (Phase 11).
- Durable SQLite run persistence & cloud security hardening (Phase 12).
