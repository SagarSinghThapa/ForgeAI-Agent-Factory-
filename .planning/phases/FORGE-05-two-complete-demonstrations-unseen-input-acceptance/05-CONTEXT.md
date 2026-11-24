# Phase 5: Two Complete Demonstrations & Unseen-Input Acceptance — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  
**Source Authority:** OceanAI Junior GenAI Engineer Recruitment Assignment & Phase 5 Directives  

---

<domain>
## Phase Boundary

Phase 5 unifies all previously tested independent modules (ingestion, intake, groundability, generator, tools, evaluator, judge, critic-optimizer, reporter, runner) into a production-grade, unattended Agent Factory Orchestrator (`forge/factory/`).
It executes and packages the two mandatory OceanAI recruitment assignment demonstration packages (HR Policy Assistant and Maritime Spare-Parts Procurement Assistant), validates complete headless execution on a third disjoint unseen domain, and verifies end-to-end resilience (interruption recovery, duplicate execution locking, and model timeout handling).

It encompasses:
1. **End-to-End Factory Orchestrator (`forge/factory/orchestrator.py` & `cli.py`):**
   - Single unified pipeline entry point accepting:
     - 1-paragraph business brief (string or file path).
     - Document folder path.
     - Target output directory.
     - Model configuration (`provider`, `model`, `temperature`, `timeout`).
     - Optimization budget ($\le 3$ iterations).
   - Executes the complete 17-stage lifecycle unattended:
     1. Ingest and index multi-format documents (PDF, CSV, TXT, DOCX).
     2. Inspect corpus and synthesize $\le 5$ clarifying questions.
     3. Apply conservative defaults in unattended mode (no human blocking).
     4. Generate validated structured requirements contract.
     5. Perform groundability assessment and anti-hallucination screening.
     6. Synthesize declarative `AgentDefinition` (Pydantic schema validated).
     7. Enforce strict tool attachment policy (only attach justified tools).
     8. Generate $\ge 20$ evidence-backed evaluation cases (balanced across 7 categories).
     9. Freeze dataset into active dev set (75%) and held-out test set (25%).
     10. Execute all development evaluation cases through `AgentRunner`.
     11. Judge every case independently using hybrid deterministic + debiased semantic judge.
     12. Diagnose all non-passing cases using OceanAI failure taxonomy.
     13. Run autonomous closed-loop optimization loop ($\le 3$ iterations).
     14. Select and lock best validated agent version (with rollback on regression).
     15. Execute held-out test partition strictly once on final agent.
     16. Generate candid Markdown and JSON Quality Reports with scorecards and post-mortems.
     17. Package and export complete artifact tree and runnable agent definition.
2. **Resilience, Checkpointing & Recovery Engine (`forge/factory/recovery.py`):**
   - Stage-by-stage checkpointing: saves `StageCheckpoint` after every pipeline stage.
   - Crash resumption: supports `--resume {run_id}`, reloading state and continuing from the last successful stage without repeating completed work.
   - Duplicate run prevention: creates atomic `.factory.lock` in output directory; rejects concurrent or duplicate conflicting invocations.
   - Clean error boundary: captures fatal exceptions, writes failure telemetry, and releases locks cleanly.
3. **Demonstration Package A: HR Policy Assistant (`artifacts/demonstrations/demo_a_hr_policy/`):**
   - Realistic HR corpus: Annual leave, remote work guidelines, medical benefits, and employee handbook.
   - Explicit synthetic-data labeling and committed generation prompt (`demonstrations/hr_policy/SYNTHESIS_PROMPT.md`).
   - Verifies: policy answers, precise citations, handling of unavailable perks, refusal of unsupported compensation queries, and absence of irrelevant tools (calculator/weather).
4. **Demonstration Package B: Maritime Spare-Parts Procurement (`artifacts/demonstrations/demo_b_maritime_spares/`):**
   - Realistic Maritime corpus: Parts catalogue CSV, procurement guidelines, engine compatibility, supplier SLAs, and export control rules.
   - Explicit synthetic-data labeling and committed generation prompt (`demonstrations/maritime_spares/SYNTHESIS_PROMPT.md`).
   - Verifies: CSV tabular lookups, math calculations, delivery lead-times, refusal of prohibited submarine nuclear parts, and justified tool attachment (`csv_lookup`, `calculator`, `current_datetime`).
5. **Third Unseen Domain Acceptance Fixture (`demonstrations/academic_regulations/`):**
   - Completely disjoint third domain (e.g. University Academic Regulations & Credit Transfers).
   - Zero application code modifications or domain branching.
   - Proves true domain-agnostic factory generalization.
6. **Complete Artifact Package Export:**
   - Every demonstration saves all 19 required artifact files: original brief, input documents, synthesis prompts, ingestion manifest, structured requirements, questions/assumptions, groundability report, initial agent definition, final agent definition, evaluation prompts, accepted evaluation cases, rejected candidate audit log, development run results, held-out run results, optimization history with unified diffs, scorecards, unresolved failure post-mortems, Markdown and JSON quality reports, and runnable agent.
</domain>

---

<decisions>
## Implementation Decisions

### 1. Unified Factory Pipeline Architecture (`forge/factory/orchestrator.py`)
- **D-01: Pure Orchestration without Domain Leakage:**
  - The orchestrator coordinates existing domain-agnostic components:
    `DocumentIngestionPipeline` $\to$ `IntakeInterviewer` $\to$ `GroundabilityGuard` $\to$ `DeclarativeAgentGenerator` $\to$ `EvaluationGenerator` $\to$ `EvaluationHarness` $\to$ `HybridJudge` $\to$ `FailureClassifier` $\to$ `OptimizationLoop` $\to$ `HonestReporter`.
  - Zero hardcoded strings or conditional logic for HR, maritime, or academic domains in core code.
- **D-02: Unattended Mode Contract:**
  - When `--unattended` is active (default), `IntakeInterviewer` synthesizes clarifying questions, logs them, and applies conservative default assumptions derived from document context and brief (e.g. `audience="authorized personnel"`, `tone="professional and factual"`, refusal of undocumented queries).
  - Checkpoint approval gates (e.g. groundability gaps) auto-approve in unattended mode with conservative logging of ungrounded scope exclusions.

### 2. Resilience, Checkpoint Persistence & Crash Resumption (`forge/factory/recovery.py`)
- **D-03: Stage-by-Stage Checkpointing:**
  - After each of the 17 stages, the orchestrator serializes a `StageCheckpoint` into `{output_dir}/checkpoints/stage_{stage_index}_{stage_name}.json`.
  - Contains: `stage_index`, `stage_name`, `timestamp`, `telemetry`, and references to persisted intermediate data files (ingested chunks JSON, requirements JSON, agent definition JSON, eval dataset JSON).
- **D-04: Resumption Mechanism:**
  - `orchestrator.resume(checkpoint_dir)` inspects existing stage checkpoints, finds the highest completed `stage_index`, loads serialized state, and resumes execution at `stage_index + 1`.
  - Avoids re-ingesting documents, re-generating evaluation cases, or re-running completed optimization iterations.
- **D-05: Lockfile Concurrency Guard:**
  - On startup, the factory creates `{output_dir}/.factory.lock` containing PID and timestamp.
  - If lock exists and PID is alive: aborts with `ConcurrencyError: Output directory is locked by active factory process.`
  - On completion or graceful exit: lockfile is deleted.

### 3. Demonstration Data Packaging & Provenance
- **D-06: Synthetic Data Grounding & Transparency:**
  - Synthetic documents are explicitly marked with `# SYNTHETIC DATASET — FORGEAI DEMONSTRATION` headers.
  - The exact system and user prompts used to synthesize the document collections are committed alongside the documents in `demonstrations/{domain}/SYNTHESIS_PROMPT.md`.
- **D-07: Minimum Case Guarantee:**
  - Both Demonstration A and Demonstration B guarantee $\ge 20$ valid, evidence-backed evaluation cases across all 7 required categories.
  - The active development set contains $\ge 15$ cases; the isolated held-out set contains $\ge 5$ cases.

### 4. Measurable Telemetry & Honest Reporting
- **D-08: Complete Telemetry Log:**
  - `FactoryRunManifest` logs:
    - Wall-clock runtime and per-stage latency in milliseconds.
    - Model call counts, token usage (if reported by provider), and provider status.
    - Baseline pass rate, per-iteration pass rates, and held-out pass rate.
    - Categorized failure counts (pass, fail, unverified, runtime errors).
- **D-09: Zero-Fabrication Guarantee:**
  - All scores reflect actual execution results from `AgentRunner` and `HybridJudge`.
  - If a demonstration agent achieves 80%, the report states 80% and explains remaining failures honestly via `FailurePostMortem`.

### 5. Runnable Agent Packaging
- **D-10: Self-Contained Deployment Artifact:**
  - The output directory contains `runnable_agent/`:
    - `agent_definition.json`: Locked final agent blueprint.
    - `index/`: Persisted BM25 index JSON.
    - `run.bat` / `run.py`: One-line launcher running `AgentRunner` in interactive CLI mode.
</decisions>

---

<verification_plan>
## Phase 5 Verification Strategy

Phase 5 will be verified through 3 levels of testing:
1. **Factory Orchestrator & Resilience Tests (`tests/test_factory_orchestrator.py`):**
   - End-to-end execution of `AgentFactoryOrchestrator` on mock corpus.
   - Verification of unattended conservative defaults (zero human blocking).
   - Test stage-by-stage checkpointing and resumption after simulated crash at stage 8.
   - Test lockfile duplicate execution prevention.
   - Test error handling on corrupted documents and model timeouts.
2. **Demonstration Runs A & B Verification (`tests/test_demonstrations.py`):**
   - Execute Demonstration A (HR Policy) unattended, verify all 19 artifacts exist in `artifacts/demonstrations/demo_a_hr_policy/`, check $\ge 20$ eval cases, citation provenance, and refusal of unsupported perks.
   - Execute Demonstration B (Maritime Spares) unattended, verify all 19 artifacts exist in `artifacts/demonstrations/demo_b_maritime_spares/`, check $\ge 20$ eval cases, CSV lookup, math calculation, and refusal of prohibited nuclear components.
   - Verify both final agents load and execute cleanly in `AgentRunner`.
3. **Third Unseen Domain & Final Acceptance (`tests/test_unseen_acceptance.py`):**
   - Execute factory unattended against a completely unseen third domain (e.g. University Academic Regulations).
   - Verify zero domain hardcoding in application source code.
   - Confirm complete 145 regression tests + all new Phase 5 tests pass with 100% pass rate.
</verification_plan>
