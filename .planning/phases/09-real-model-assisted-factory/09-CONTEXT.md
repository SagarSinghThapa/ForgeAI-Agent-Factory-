# Phase 9 (v1.1 Phase 3): Real Model-Assisted Factory - Context

**Gathered:** 2026-11-25
**Status:** Ready for planning (`/gsd-plan-phase 9`)

<domain>
## Phase Boundary

Phase 9 connects the hardened `NVIDIANemotronClient` and strict `resolve_llm_client()` from Phase 8 into ForgeAI's full FastAPI + `AgentFactoryOrchestrator` lifecycle so new agents are interviewed, groundability-audited, executed, evaluated, and optimized with genuine model inference — while keeping deterministic security/judge vetoes independent, preserving offline/CLI compatibility, and enforcing honest readiness verdicts:

1. Propagate selected `model_provider` and `model_name` from Next.js (`run-launcher.tsx`) through FastAPI (`POST /api/runs`, `POST /api/runs/{id}/resume`) into `RunExecutionManager` and `AgentFactoryOrchestrator`.
2. Resolve the real `BaseLLMClient` via `resolve_llm_client(provider, model_name, strict=True)` in `start_run()` and `resume_run()` — never passing `llm_client=None` when a provider is requested, and failing fast on unavailable credentials/providers.
3. Convert `IntakeInterviewer` and `GroundabilityGuard` LLM paths to native `async`/`await` calling `await llm_client.complete()`, fix the `format_untrusted_document(..., source=...)` `TypeError` in `GroundabilityGuard._assess_with_llm*()`, and inject `self.llm_client` into `GroundabilityGuard`.
4. Ensure `AgentRunner` and `SemanticJudge` receive the resolved `llm_client` across optimization (Stages 6–7) and held-out validation (Stage 8), while keeping `DeterministicJudge` vetoes and security invariants strictly intact.
5. Record per-stage and aggregate LLM telemetry (`execution_mode`, `provider`, `model_name`, `llm_calls_count`, `retry_count`, `llm_latency_ms`, token usage, `fallback_used`) in `StageTelemetry`, `manifest.json`, and `quality_report.json`/`.md`.
6. Enforce `HonestReporter` readiness gating so `deterministic_only` (`llm_client=None`) or `mixed_fallback` runs never receive `ready_for_deployment`.

*(Out of scope for Phase 9: full College Placement Assistant live Nemotron acceptance run — Phase 10; ChatGPT-style conversational workspace & clarification UI — Phase 11; durable SQLite/cloud deployment hardening — Phase 12; Gemini additions.)*

</domain>

<decisions>
## Implementation Decisions

### 1. Provider Selection & Strict Resolution (`FACT-01`, `FACT-05`)
- **D-01 (Next.js Launcher & API Defaults):** Update `web/src/components/runs/run-launcher.tsx` and `POST /api/runs` / `RunExecutionManager.start_run()` defaults so **NVIDIA Nemotron (`nvidia/nemotron-3.5-lightning-30b-a3b`)** is the default Inference Engine, while keeping **Ollama Local (`llama3.2:3b`, `qwen2.5:3b`)** selectable and parsing `model_provider` + `model_name` cleanly in `FormData` instead of hardcoding `"ollama"`.
- **D-02 (Strict Resolution on `start_run` and `resume_run`):** `RunExecutionManager.start_run()` and `resume_run()` call `resolve_llm_client(provider=model_provider, model_name=model_name, strict=True)` **before** launching background orchestration. Persist `model_provider` and `model_name` in `run_status.json` / `FactoryConfig` so `resume_run()` restores the exact same provider instead of resetting to defaults.
- **D-03 (Fail Fast & Zero Silent Substitution):** Unavailable credentials, offline Ollama, or invalid models fail fast at `POST /api/runs` or `POST /api/runs/{id}/resume` with explicit HTTP `400` (`ValueError`/`ProviderConnectionError` for missing config) or `503` (`ProviderConnectionError` / `LLMProviderError` for unreachable provider). Never substitute deterministic extraction or a different provider when an LLM-assisted run is requested.

### 2. Async Intake & Groundability Guard (`FACT-02`, `FACT-03`)
- **D-04 (Non-Blocking Async Methods + Sync Wrappers):** Add native async methods on `IntakeInterviewer` (`generate_questions_async`, `conduct_interview_async`, `synthesize_requirements_async`) and `GroundabilityGuard` (`assess_capability_async`, `evaluate_requirements_async`) that call `await self.llm_client.complete(...)` directly on the FastAPI event loop. Retain synchronous wrappers (`generate_questions`, `conduct_interview`, `synthesize_requirements`, `assess_capability`, `evaluate_requirements`) for existing CLI callers and offline unit tests.
- **D-05 (`GroundabilityGuard` Bug Fixes & Injection):** Fix `format_untrusted_document(content=c.content, doc_id=c.metadata.doc_id, metadata={"source": f"{c.metadata.source_filename} (Chunk: {c.chunk_id})"})` in `forge/guard/checker.py` (eliminating the silent `TypeError` fallback), and pass `llm_client=self.llm_client` into `GroundabilityGuard(index=self.index, llm_client=self.llm_client)` inside `AgentFactoryOrchestrator._run_stage_groundability()`.
- **D-06 (Explicit Mid-Run Error Propagation):** When `self.llm_client` is present (an LLM-assisted run), transient/fatal provider errors after Phase 8 bounded retries inside Intake, Groundability, Runner, or SemanticJudge must fail the stage/run explicitly rather than silently falling back to deterministic extraction. Deterministic paths execute ONLY when `llm_client is None` (e.g., offline deterministic unit tests or explicit CLI `--provider none`/no-LLM mode).

### 3. Runner, SemanticJudge & Deterministic Invariants (`FACT-04`)
- **D-07 (End-to-End Client Injection & Independent Vetoes):** Inject `self.llm_client` into `AgentRunner` and `SemanticJudge` during Optimization (Stages 6–7) and Held-Out Validation (Stage 8). Preserve `DeterministicJudge` vetoes (keyword/fact containment, verified citation IDs, refusal enforcement), `GroundabilityGuard._enforce_security_and_grounding_invariants()`, `<untrusted_document>` delimiters, AST-only calculator, and path traversal guards strictly independent of LLM output.
- **D-08 (Frozen Dataset & Held-Out Isolation):** Keep `dev` vs `held_out` dataset splits frozen once generated at Stage 5 (`eval_generation`); held-out cases are evaluated strictly once at Stage 8 (`_run_stage_held_out`) using `self.best_agent`.

### 4. Stage Telemetry, Execution Mode & Readiness Gating (`FACT-06`)
- **D-09 (Per-Stage & Run-Level Telemetry):** Snapshot `self.llm_client.get_telemetry()` deltas before and after each LLM-capable stage (`INTAKE`, `GROUNDABILITY`, `CRITIC_OPTIMIZATION`, `HELD_OUT_VALIDATION`) and record `llm_calls`, `retry_count`, `llm_latency_ms`, `prompt_tokens`, `completion_tokens`, and `reasoning_tokens` in `StageTelemetry.metrics` as well as run totals in `manifest.json` and `quality_report.json`. Token counts remain `None` when a provider omits usage metadata.
- **D-10 (Honest `execution_mode` & Verdict Gating):** Record `execution_mode` (`"model_assisted"`, `"deterministic_only"`, or `"mixed_fallback"`), `provider`, `model_name`, `llm_calls_count`, and `fallback_used` on `QualityReport` and `FactoryManifest`. Update `HonestReporter._determine_verdict()` so `ReadinessVerdict.READY_FOR_DEPLOYMENT` is **forbidden** unless `execution_mode == "model_assisted"` and `llm_calls_count > 0`; deterministic-only or fallback runs are capped at `ReadinessVerdict.NEEDS_HUMAN_REVIEW` (or `CONDITIONAL_APPROVAL` with explicit non-LLM disclosure) and never labeled LLM-validated.

### 5. Budgets, Cancellation, Recovery & Historical Preservation
- **D-11 (Budgets, Cancellation & Lock Release):** Enforce bounded `max_iterations` (`1..3`) and `min_eval_cases` (`5..100`), ensure `asyncio.CancelledError` and provider failures cleanly release `RecoveryManager` locks and persist `"failed"` / `"cancelled"` status in `run_status.json`, and preserve CLI (`forge/cli.py`) + historical `artifacts/demonstrations/` bundles 100% untouched.

</decisions>

<risks>
## Phase 9 Risks & Mitigations

1. **Existing Unit Test Compatibility (`test_intake.py`, `test_groundability.py`, `test_factory_orchestrator.py`):** Offline tests construct `AgentFactoryOrchestrator(llm_client=None)`, `IntakeInterviewer(llm_client=None)`, or call sync `assess_capability()`. Keeping `llm_client=None` as valid `"deterministic_only"` mode in offline tests while enforcing `strict=True` in API `start_run()`/`resume_run()` preserves offline test speed without weakening real API enforcement.
2. **`test_new_run_ingestion_safety.py` & `test_ui_readiness_badges.py` Coupling:** Offline API ingestion tests (`test_manager_start_run_three_txt_uploads_isolated`, `test_text_variant_uploads_stage_and_ingest_end_to_end`) call `start_run()` / `POST /api/runs` without live NVIDIA/Ollama credentials. Those tests must monkeypatch `resolve_llm_client` (or inject a mock `BaseLLMClient`) cleanly rather than weakening `strict=True` production checks. Also note `verify_new_run_e2e.py` currently asserts `ReadinessVerdict == ready_for_deployment` — with a real Nemotron/mocked `model_assisted` run it remains valid, whereas `deterministic_only` runs will accurately report capped verdicts.
3. **LLM Call Budget & Wall-Clock Latency on Full Factory Runs:** A single factory run across Intake (`2` calls) + Groundability (`N` capabilities) + Optimization (`<=3` iterations * `dev_cases` * 2 for Runner + SemanticJudge) + Held-Out (`held_out_cases` * 2) can execute ~60–150 LLM calls. Using Nemotron 3.5 Lightning (with thinking disabled on JSON stages) keeps hosted runs fast; avoid running full hosted evaluations in automated unit/CI suites (`pytest -m "not live_llm"`).
4. **Silent `try/except` Fallbacks Hiding Real Failures:** Existing `try/except` blocks in `IntakeInterviewer.generate_questions()`, `GroundabilityGuard.assess_capability()`, and `AgentRunner.run_turn()` catch `Exception` and silently swap deterministic logic. In Phase 9, when `llm_client` is provided for a model-assisted run, provider exceptions must surface explicitly instead of masking outages as 100% deterministic passes.
5. **Running Background Daemons & Historical Immutability:** FastAPI (`:8000`) and Next.js (`:3000`) may remain active; `artifacts/demonstrations/demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic` must remain byte-identical.

</risks>

<acceptance_criteria>
## Blocking Acceptance Criteria (Phase 9 Completion Gates)

1. **UI-to-Orchestrator Provider Propagation (`FACT-01`):**
   - `web/src/components/runs/run-launcher.tsx` sends actual selected `model_provider` (`"nemotron"` default, `"ollama"` option) and `model_name`, and `npx tsc --noEmit`, `npm run lint`, and `npm run build` pass cleanly.
   - `RunExecutionManager.start_run()` and `resume_run()` resolve the real `BaseLLMClient` via `resolve_llm_client(..., strict=True)` and persist provider/model across resume checkpoints.
2. **Async Intake & Fixed Groundability (`FACT-02`, `FACT-03`):**
   - Zero `.generate()` calls remain in async orchestrator stages (`IntakeInterviewer` and `GroundabilityGuard` execute `await llm_client.complete()`).
   - `GroundabilityGuard._assess_with_llm*()` formats `<untrusted_document>` with `metadata={"source": ...}` without `TypeError`, passes prompt-injection defense tests, and receives `self.llm_client` from `AgentFactoryOrchestrator`.
3. **Model Injection & No Silent Fallback (`FACT-04`, `FACT-05`):**
   - Missing credentials, offline provider, or mid-run `LLMProviderError`/`ProviderRateLimitError`/`ProviderTimeoutError` fails fast (HTTP 400/503 on launch/resume, explicit stage failure mid-run) with zero silent substitution to deterministic mode.
   - `AgentRunner`, `SemanticJudge`, and `DeterministicJudge` vetoes operate together cleanly across optimization and held-out stages.
4. **Telemetry & Honest Readiness Gating (`FACT-06`):**
   - `StageTelemetry.metrics`, `manifest.json`, and `quality_report.json`/`.md` record `execution_mode`, `provider`, `model_name`, `llm_calls_count`, `retry_count`, `llm_latency_ms`, token counts, and `fallback_used`.
   - Deterministic-only (`llm_client=None`) runs never receive `ReadinessVerdict.READY_FOR_DEPLOYMENT`.
5. **Regression, Security & Preservation:**
   - Offline unit/API suite (`pytest -m "not live_llm and not browser_e2e"`), historical demo integrity (`test_audit_verification.py`, `test_demonstrations.py`, `git status artifacts/demonstrations/`), and `scripts/scan_secrets.py` all pass with 0 regressions and 0 secrets.

</acceptance_criteria>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing Phase 9:**
- `.planning/PROJECT.md`
- `.planning/REQUIREMENTS.md` (`FACT-01..06`, lines 158–165)
- `.planning/ROADMAP.md` (`Phase 9 / v1.1 Phase 3`, lines 183–196)
- `.planning/phases/08-nvidia-nemotron-reliability/08-CONTEXT.md` & `08-VERIFICATION.md`
- `.planning/codebase/ARCHITECTURE.md`, `INTEGRATIONS.md`, & `CONCERNS.md`
- `forge/core/llm/base.py`, `forge/core/llm/factory.py`, `forge/core/llm/nemotron.py`
- `forge/api/routes/runs.py` & `forge/api/manager.py`
- `forge/factory/orchestrator.py` & `forge/factory/models.py`
- `forge/intake/interviewer.py` & `forge/guard/checker.py`
- `forge/runner/runner.py`, `forge/judge/semantic.py`, `forge/judge/hybrid.py`
- `forge/reporter/reporter.py` & `forge/reporter/models.py`
- `web/src/components/runs/run-launcher.tsx`
- `forge/cli.py`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `forge/core/llm/factory.py`: `resolve_llm_client(provider, model_name, strict=True)` implemented and verified in Phase 8.
- `forge/core/llm/base.py`: `BaseLLMClient.get_telemetry()` returns thread-safe `ClientTelemetrySnapshot` (`call_count`, `retry_count`, `total_latency_ms`, `prompt_tokens`, `completion_tokens`, `reasoning_tokens`).
- `forge/factory/orchestrator.py`: Already passes `self.llm_client` to `IntakeInterviewer`, `SemanticJudge`, and `AgentRunner`, and records `StageTelemetry` per stage.

### Integration Gaps Confirmed
- `forge/api/manager.py`: Lines 414 & 460 construct `AgentFactoryOrchestrator` without `llm_client`; `resume_run()` omits `model_provider` and `model_name`.
- `forge/factory/orchestrator.py`: Line 288 constructs `GroundabilityGuard(index=self.index)` without `llm_client=self.llm_client`.
- `forge/guard/checker.py`: Line 86 passes `source=...` instead of `metadata={"source": ...}` to `format_untrusted_document()`, and line 120 calls synchronous `.generate()`.
- `forge/intake/interviewer.py`: Lines 74 & 306 call synchronous `.generate()`.
- `forge/reporter/reporter.py`: `_determine_verdict()` checks only pass rates and false-acceptance flags without verifying `execution_mode == "model_assisted"`.
- `web/src/components/runs/run-launcher.tsx`: Line 51 hardcodes `model_provider="ollama"`; lines 177–178 omit NVIDIA Nemotron.

</code_context>

<specifics>
## Specific Ideas

- Keep offline deterministic factory tests (`test_factory_orchestrator.py`, `test_factory_resilience.py`, `test_unseen_acceptance.py`) running fast without network access by preserving `llm_client=None` support in `AgentFactoryOrchestrator` directly while enforcing `resolve_llm_client(..., strict=True)` at the API boundary (`RunExecutionManager`) and gating `READY_FOR_DEPLOYMENT` in `HonestReporter`.

</specifics>

<deferred>
## Deferred Ideas

- **End-to-End Live Hosted College Placement Acceptance Run (`EVALV11-01..05`):** Strictly **Phase 10**.
- **ChatGPT-Style Conversational Workspace & Interactive `<= 5` Question Clarification UI (`UI-01..05`):** Strictly **Phase 11**.
- **Durable SQLite Persistence Across Restarts & Cloud Security Hardening (`DEPLOY-01..04`):** Strictly **Phase 12**.
- **Google Gemini Provider:** Deferred unless NVIDIA Nemotron fails acceptance criteria.

</deferred>

---

*Phase: 09-real-model-assisted-factory*
*Context gathered: 2026-11-25*
