# Technical Concerns, Integration Risks & Deployment Blockers

**Mapped:** 2026-11-25

---

## 1. Critical Deployment Blockers (Confirmed)

### Blocker 1 — API Factory Runs Silently Execute with `llm_client=None`
- **Locations:** `forge/api/manager.py` (`start_run` line ~409, `resume_run` line ~447), `forge/factory/orchestrator.py` (line 273), `web/src/components/runs/run-launcher.tsx` (lines 51, 172–179).
- **Impact:** Users select an Inference Engine in Next.js (`model_provider="ollama"`, `model_name="llama3.2:3b"`), which is persisted in `FactoryConfig` and `manifest.json`, yet `RunExecutionManager` passes `llm_client=None` to `AgentFactoryOrchestrator`.
- **Honesty Risk:** Optimization and held-out evaluations run deterministic chunk-echo fallback (`AgentRunner`) and deterministic keyword containment (`DeterministicJudge`), yet `HonestReporter` outputs `"debiased judge verdicts"`, attributes misses to `"the model"`, and grants `"ready_for_deployment"` (e.g., `college_placement_verified_1795550580` got `95.0%` dev / `100.0%` held-out with `approved_scope: []` and zero LLM calls).

### Blocker 2 — NVIDIA Nemotron Configured Model Deprecated & Reasoning Token Truncation
- **Locations:** `forge/core/config.py` (`nvidia_model = "nvidia/llama-3.1-nemotron-70b-instruct"`), `.env.example`, `forge/core/llm/nemotron.py`, `debug_nemotron_raw.py`.
- **Impact:**
  1. `nvidia/llama-3.1-nemotron-70b-instruct` is **not present** on `https://integrate.api.nvidia.com/v1/models` (confirmed via live `/v1/models` catalog query).
  2. Current NVIDIA Nemotron models (e.g., `nvidia/nemotron-3.5-lightning-30b-a3b`) emit reasoning tokens in `message.reasoning_content` before `message.content`; low `max_tokens` budgets cause `content == ""` (`ProviderSchemaError`).
  3. `NVIDIANemotronClient.complete()` lacks bounded retries/backoff for transient 429 rate limits or 5xx errors.

### Blocker 3 — `GroundabilityGuard` & `IntakeInterviewer` LLM Interface Bugs
- **Locations:** `forge/guard/checker.py` (`_assess_with_llm` lines 82–87, 120), `forge/intake/interviewer.py` (lines 74, 306), `forge/factory/orchestrator.py` (line 273).
- **Impact:**
  1. `checker.py` calls `format_untrusted_document(content=..., doc_id=..., source=...)`, causing `TypeError` (valid arg is `metadata={...}`) and silent fallback to `_assess_deterministic()` on every run.
  2. `orchestrator.py` constructs `GroundabilityGuard(index=self.index)` without `llm_client=self.llm_client`.
  3. `checker.py` and `interviewer.py` call synchronous `self.llm_client.generate()`, blocking FastAPI's asyncio event loop thread via `ThreadPoolExecutor.result()` during LLM inference.

### Blocker 4 — Upload Extension vs Ingestion Parser Mismatch
- **Locations:** `forge/api/routes/runs.py` (`ALLOWED_EXTENSIONS`: `{".txt", ".md", ".csv", ".json", ".pdf", ".docx", ".log", ".yaml", ".yml"}`), `forge/ingestion/pipeline.py` (`parsers`: `{".pdf", ".docx", ".csv", ".txt"}`).
- **Impact:** `.md`, `.json`, `.log`, `.yaml`, and `.yml` pass upload validation and are saved to `documents/`, then silently skipped during ingestion (`total_docs: 0` if only Markdown files are uploaded).

---

## 2. Operational & Architecture Risks

- **In-Memory API State (`RunExecutionManager.active_runs` & `chat._runner_cache`):**
  - Background tasks run via bare `asyncio.create_task()` without shutdown cancellation or persisted runner config recovery (`resume_run()` drops `model_provider`/`model_name` when rebuilding `FactoryConfig`).
  - `_runner_cache` in `chat.py` holds runners in memory indefinitely without eviction or reload if a run finishes/updates.
- **Ollama CPU Bottleneck:** Local `llama3.2:3b` takes ~50–70s per turn on CPU; running a full ~75–130 call factory pipeline locally on CPU takes >1 hour, making fast hosted inference (Nemotron and/or Gemini) essential for interactive factory runs.
- **Uncommitted Local Workspace State:** Modified ingestion-safety files (`manager.py`, `runs.py`, `orchestrator.py`, `test_ui_readiness_badges.py`), untracked debug scripts (`verify_nemotron.py`, `debug_nemotron_raw.py`, `scripts/verify_new_run_e2e.py`), new test (`tests/test_new_run_ingestion_safety.py`), and `artifacts/runs/` are not yet committed locally.
- **Next.js Dev Server Cache Invalidation:** Running `npm run build` while `next dev` is running causes `:3000` to stall/500 until `next dev` is restarted.
