# System Architecture

**Mapped:** 2026-11-25

---

## 1. High-Level Layered Design

ForgeAI separates the autonomous agent-building core (`forge/`) from the HTTP integration layer (`forge/api/`) and reviewer dashboard (`web/`):

```
Next.js Dashboard (web/)
   │  fetch() FormData / JSON
   ▼
FastAPI API Layer (forge/api/)
   ├── runs.py ──▶ RunExecutionManager (manager.py) ──▶ asyncio background task
   │                                                          │
   ├── artifacts.py ──▶ artifacts/{demonstrations,runs}/      ▼
   └── chat.py ──▶ get_active_llm_client() ──▶ AgentRunner   AgentFactoryOrchestrator (10-stage pipeline)
```

---

## 2. Factory Pipeline Lifecycle (`forge/factory/orchestrator.py`)

`AgentFactoryOrchestrator` executes stages sequentially with stage-by-stage checkpoints (`RecoveryManager` in `forge/factory/recovery.py`) and PID lock protection (`.factory.lock`):

1. **Stage 1 — Ingestion (`_run_stage_ingestion`):**
   - Resolves `documents_dir` and `output_dir / "documents"` safely via `resolve_safe_path`, skipping same-file copies idempotently (`_is_same_file`) and refusing differing-content overwrites (`_sha256_file`).
   - Invokes `DocumentIngestionPipeline.ingest_directory()` -> `BM25Index` -> persists `runnable_agent/index.json` and `ingestion_manifest.json`.
2. **Stage 2 — Intake (`_run_stage_intake`):**
   - `IntakeInterviewer(llm_client=self.llm_client)` produces up to 5 clarifications and `StructuredRequirements`.
   - *Current Defect:* Calls synchronous `self.llm_client.generate()` inside async orchestration; falls back to regex defaults when `llm_client=None`.
3. **Stage 3 — Groundability (`_run_stage_groundability`):**
   - `GroundabilityGuard(index=self.index)` evaluates each `must_answer_topics` capability against BM25 evidence (`SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`).
   - *Current Defect:* `orchestrator.py` omits `self.llm_client` here, and `GroundabilityGuard._assess_with_llm` calls `format_untrusted_document(..., source=...)` causing `TypeError` and silent fallback to `_assess_deterministic`.
4. **Stage 4 — Agent Synthesis (`_run_stage_agent_synthesis`):**
   - Deterministic compiler (`DeclarativeAgentGenerator.generate`) routes `SUPPORTED` capabilities to `approved_scope`, forces `UNSUPPORTED`/`PARTIALLY_SUPPORTED` into `refusal_boundaries`, enforces `ToolAttachmentGuard`, and builds `AgentDefinition`.
5. **Stage 5 — Evaluation Generation (`_run_stage_eval_generation`):**
   - Deterministic `EvaluationGenerator.generate_dataset()` produces dev + held-out partitions (`>= 20` cases across 7 categories) with structural quality filters and rejection logs.
6. **Stage 6 & 7 — Closed-Loop Critic-Optimizer (`_run_stage_optimization`):**
   - `OptimizationLoop` (`forge/optimizer/loop.py`) evaluates baseline + up to 3 iterations strictly on `dataset.cases` (`use_held_out=False`).
   - `EvaluationHarness` executes `AgentRunner` + `HybridJudge(semantic_judge=SemanticJudge(llm_client))`.
   - `FailureClassifier` maps misses to `RETRIEVAL_MISS`, `PROMPT_DEFECT`, `HALLUCINATION`, `WRONG_REFUSAL`, or `UNVERIFIED`; `SurgicalPatcher` applies checksum-tracked diffs and rolls back on safety regressions (`FALSE_ACCEPTANCE`).
7. **Stage 8 — Held-Out Validation (`_run_stage_held_out`):**
   - Runs `best_agent` once on `dataset.held_out_cases` (`use_held_out=True`).
8. **Stage 9 — Honest Reporting (`_run_stage_reporting`):**
   - `HonestReporter` compiles JSON + Markdown reports and computes `ReadinessVerdict` (`ready_for_deployment` if `min(dev, held_out) >= 0.90` and zero false acceptances, `conditional_approval` `>= 0.75`, else `needs_human_review`).
9. **Stage 10 — Packaging (`_run_stage_packaging`):**
   - Writes `runnable_agent/` (`agent_definition.json`, `index.json`, `run.py`, `run.bat`) and `manifest.json` with SHA-256 hashes of every artifact.

---

## 3. Generic Agent Runtime & Judge Boundaries

- **Runtime (`forge/runner/runner.py`):**
  1. `_check_refusal_boundaries()`: Pre-checks prohibited topics (distinguishing availability questions from execution requests).
  2. `HybridRetriever.retrieve()`: BM25 + expanded query fusion + polarity metadata.
  3. `_dispatch_applicable_tools()`: Dispatches allowlisted tools (`self.allowed_tools`).
  4. `_synthesize_response_llm()` (with `format_untrusted_document` prompt-injection isolation) or `_synthesize_response_fallback()` (verbatim chunk dump if `llm_client=None` or exception).
  5. `_verify_citations_and_grounding()`: Flags unverified chunk IDs as `grounded=False`.
- **Independent Judge (`forge/judge/hybrid.py`):**
  - `DeterministicJudge` always runs first and exerts an unconditional `DETERMINISTIC_VETO` (`FAIL`) on empty responses, wrong refusals, fabricated/unverified citations, or tool violations.
  - `SemanticJudge` (`forge/judge/semantic.py`) evaluates factual consistency & claim support (`temperature=0.0`) with programmatic verbosity penalties and forward/reverse position-bias checks; returns `MODEL_TIMEOUT_OR_UNAVAILABLE` -> `VerdictStatus.UNVERIFIED` on outages.
  - When `semantic_judge=None`, `HybridJudge` falls back to `DeterministicJudge.fact_containment_score`.
