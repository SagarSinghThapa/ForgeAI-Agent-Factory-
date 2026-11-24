# Phase 4: Closed-Loop Critic–Optimizer & Honest Reporting — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  
**Source Authority:** OceanAI Junior GenAI Engineer Recruitment Assignment & Phase 4 Directives  

---

<domain>
## Phase Boundary

Phase 4 delivers the autonomous self-correction loop and honest quality reporting engine for ForgeAI.
Given an initial declarative agent and the frozen evaluation dataset generated in Phase 3, Phase 4 closes the loop: it systematically diagnoses evaluation failures, applies targeted surgical modifications to retrieval parameters or system prompts ($\le 3$ iterations), validates candidate improvements on the development set, tests the best agent against a strictly isolated held-out test set, and produces an unvarnished, auditable quality report.

It encompasses:
1. **Diagnostic Failure Classifier (`forge/optimizer/classifier.py`):**
   - Ingests `CaseExecutionResult` instances from `EvaluationHarness` runs.
   - Categorizes every failed evaluation case into an explicit 4-part primary failure taxonomy:
     - `retrieval_miss`: Retriever failed to fetch chunks containing required facts.
     - `prompt_defect`: Retrieved context contained required facts, but agent omitted them or failed instructions.
     - `hallucination`: Agent fabricated facts not grounded in retrieved context or failed citation provenance.
     - `wrong_refusal`: False refusal of an answerable question, or failure to refuse a prohibited topic.
   - Diagnostic subcategories: `tool_defect` (missing/unauthorized tool calls), `citation_error` (fabricated chunk IDs), `contract_violation` (output schema mismatch).
   - Preserves uncertainty: Does not force ambiguous or unverified failures into false diagnoses; records confidence and diagnostic rationale.
2. **Surgical Configuration & Prompt Patcher (`forge/optimizer/patcher.py`):**
   - Applies targeted, surgical adjustments instead of blind full regeneration:
     - `retrieval_miss`: Increases `top_k`, adjusts similarity thresholds, or enhances query expansion parameters.
     - `prompt_defect`: Appends discrete instruction refinements under an explicit `# OPTIMIZED INSTRUCTIONS` section.
     - `hallucination`: Injects strict negative grounding constraints and mandates explicit citation before assertions.
     - `wrong_refusal`: Refines refusal boundary phrasing or narrows topic exclusion patterns without dropping security prohibitions.
   - Produces clean unified diffs and structured mutation records (`before`, `after`, `justification`, `patch_id`).
   - Invariant: Never mutates the frozen evaluation dataset or expected ground-truth facts.
3. **Closed-Loop Optimization Controller (`forge/optimizer/loop.py`):**
   - Orchestrates iterative optimization with a strict budget of $\le 3$ iterations.
   - Workflow:
     1. Evaluate current agent on development cases (`dataset.cases`).
     2. Classify failures.
     3. Early exit if pass rate is 100% or budget exhausted.
     4. Generate candidate patch targeting primary failure mode.
     5. Check against mutation history to prevent circular or duplicate patches.
     6. Apply patch and bump version (e.g., `1.0.0` -> `1.1.0-opt1`).
     7. Re-evaluate candidate on development cases.
     8. Acceptance gate: Accept patch only if pass rate improves (or equals with fewer errors); otherwise reject and rollback.
     9. Persist iteration checkpoint to disk.
   - Retains the best validated version, not automatically the latest iteration.
4. **Held-Out Test Set Isolation:**
   - The held-out subset (`dataset.held_out_cases`) is kept strictly inaccessible during optimization iterations.
   - Evaluated exactly once on the final selected best agent to measure true generalization and detect overfitting.
5. **Honest Quality Reporter & Scorecards (`forge/reporter/reporter.py`):**
   - Generates both rich Markdown (`artifacts/reports/{agent_id}_quality_report.md`) and machine-readable JSON (`artifacts/reports/{agent_id}_quality_report.json`).
   - Exports per-iteration comparative scorecards tracking metric evolution.
   - Formulates candid root-cause analysis for remaining unresolved failures.
   - Upholds core project principle: *"A factory that claims 100% is suspicious; a factory that explains its 78% is hired."*
   - Discloses runtime limitations, model latency, token consumption, and unverified cases transparently.
6. **Multi-Domain & Live Ollama Verification:**
   - Validates failure classification, patching, optimization loop, and honest reporting on Domain A (HR Policy) and Domain B (Maritime Spares).
   - Verifies live local inference on Ollama `llama3.2:3b`.
</domain>

---

<decisions>
## Implementation Decisions

### 1. Failure Taxonomy & Classification Rules (`forge/optimizer/classifier.py`)
- **D-01: Deterministic Diagnostic Decision Trees:**
  - Fast, reproducible rules inspect `EvalCase`, `CaseExecutionResult`, `AgentExecutionTrace`, and `JudgeVerdict`:
    1. **Wrong Refusal Detection:**
       - If `case.expected_refusal is True` and `trace.response_data.get("refusal") is not True`: classified as `wrong_refusal` (sub: `false_acceptance`).
       - If `case.expected_refusal is False` and `trace.response_data.get("refusal") is True`: classified as `wrong_refusal` (sub: `false_refusal`).
    2. **Tool Defect Detection:**
       - If `case.expected_tool` is present and was not called, or unauthorized tools were invoked: classified as `tool_defect` (subordinate to primary cause or standalone subcategory).
    3. **Contract Violation Detection:**
       - If `deterministic_checks.contract_compliance is False`: classified as `contract_violation`.
    4. **Citation Error & Hallucination Detection:**
       - If `deterministic_checks.citation_validity is False` (cited non-existent chunk IDs): classified as `citation_error`.
       - If `deterministic_checks.citation_provenance is False` or `semantic_checks.contradiction_detected is True` or `semantic_checks.claim_support_score < 0.5`: classified as `hallucination`.
    5. **Retrieval Miss vs Prompt Defect Arbitration:**
       - For answerable factual cases where expected critical keywords were missing from the agent's answer:
         - Inspect all retrieved context chunks in `trace.retrieved_chunks`.
         - If fewer than 50% of expected critical keywords exist in retrieved chunks: classified as `retrieval_miss` (the retriever failed to supply necessary context).
         - If 50% or more of expected critical keywords exist in retrieved chunks: classified as `prompt_defect` (context was present, but agent instructions failed to utilize it).
    6. **Uncertainty Preservation:**
       - If `verdict.status == VerdictStatus.UNVERIFIED` (e.g. judge timeout or offline): classified as `unverified` with confidence 0.0, avoiding fabricated diagnosis.
       - If verdict is borderline (`verdict.uncertainty_flag is True`): confidence score is capped at 0.5 and rationale notes judge ambiguity.

### 2. Surgical Configuration & Prompt Patcher (`forge/optimizer/patcher.py`)
- **D-02: Surgicality Invariant (No Blind Full Regeneration):**
  - The patcher never invokes the full `DeclarativeAgentGenerator` to recreate the agent from scratch.
  - It modifies strictly isolated components of `AgentDefinition`:
    - `retrieval_config.top_k`: Incremented by 2 to 4 (bounded by min 3, max 12).
    - `retrieval_config.query_expansion_enabled`: Forced to `True` if retrieval misses occur.
    - `system_prompt`: Appends targeted directives to an isolated `# OPTIMIZED INSTRUCTIONS (Iteration {N})` section.
    - `refusal_boundaries`: Narrows ambiguity for false refusals by adding explicit permitted query patterns, or strengthens refusal directives for false acceptances.
- **D-03: Patch Auditability & Diff Generation:**
  - Every patch generates an `AgentPatch` object:
    - `patch_id`: UUID or sequential ID (e.g. `patch_001_retrieval_top_k`).
    - `target_component`: `retrieval_config` | `system_prompt` | `refusal_boundaries`.
    - `action`: `modify_param` | `append_prompt` | `refine_boundary`.
    - `diff`: Unified diff format string representing exact textual or configuration before/after changes.
    - `justification`: Natural language explanation citing the specific failures addressed.
    - `failure_category_addressed`: Primary taxonomy category targeted.

### 3. Closed-Loop Controller & Checkpoint Management (`forge/optimizer/loop.py`)
- **D-04: Strict 3-Iteration Budget:**
  - Optimization is hard-capped at 3 iterations (`max_iterations = 3`).
  - Loop termination conditions:
    1. Perfect score: 100% pass rate achieved on development set.
    2. Zero improvement: Candidate pass rate does not exceed current best.
    3. Budget exhausted: 3 iterations completed.
- **D-05: Rollback & Best-Version Retention:**
  - If a patch causes regression (candidate pass rate < current best pass rate), the candidate is rejected and the agent state rolls back to the previous best version.
  - The loop output always designates `best_agent_definition`, not blindly the latest candidate.
- **D-06: Resilient Checkpointing:**
  - At the end of each iteration, an `IterationCheckpoint` is serialized to disk (`artifacts/checkpoints/{agent_id}_iter_{N}.json`), capturing:
    - `iteration_index`: 1, 2, 3
    - `agent_definition`: Snapshot of agent at that iteration
    - `eval_run_result`: Telemetry and verdicts
    - `patch_applied`: The patch tested in this iteration
    - `status`: `ACCEPTED` | `REJECTED` | `BASELINE`
    - `score_delta`: Pass rate change relative to baseline

### 4. Held-Out Isolation Protocol
- **D-07: Strict Leakage Prevention:**
  - `EvalDataset.held_out_cases` is never passed to `FailureClassifier` or `SurgicalPatcher`.
  - The controller uses exclusively `dataset.cases` (the development slice).
  - Only after the loop terminates and the single `best_agent_definition` is locked does the runner execute `dataset.held_out_cases`.
  - Both development pass rate and held-out pass rate are reported side-by-side to highlight any generalization gap.

### 5. Honest Quality Reporter & Scorecard Schema (`forge/reporter/reporter.py`)
- **D-08: Complete Artifact Export:**
  - Generates:
    - `artifacts/reports/{agent_id}_quality_report.md` (Human-readable audit report).
    - `artifacts/reports/{agent_id}_quality_report.json` (Structured machine-readable evidence package).
- **D-09: Post-Mortem Transparency:**
  - For any case failing in the final evaluation, the reporter compiles a `FailurePostMortem`:
    - `case_id`: Identifier
    - `question`: User query
    - `expected_facts`: Ground truth facts
    - `actual_response`: Agent output
    - `retrieved_evidence`: Chunks fetched
    - `primary_failure`: Diagnosis
    - `root_cause_explanation`: Why this case resisted optimization (e.g., token limit truncation, contradictory source texts, semantic ambiguity).
- **D-10: Candid Readiness Verdicts:**
  - Production readiness is categorized into:
    - `READY_FOR_DEPLOYMENT`: Pass rate $\ge 90\%$, zero unverified/error cases, critical refusal boundaries intact.
    - `CONDITIONAL_APPROVAL`: Pass rate $75\% - 89\%$, known minor gaps documented, safety boundaries intact.
    - `NEEDS_HUMAN_REVIEW`: Pass rate $< 75\%$, security refusal boundary failure, or high rate of unverified cases.
</decisions>

---

<verification_plan>
## Phase 4 Verification Strategy

Phase 4 will be verified through 3 levels of testing:
1. **Unit Tests (`tests/test_failure_classifier.py`):**
   - Diagnosis of `retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal`, `tool_defect`, `citation_error`, `contract_violation`.
   - Verification that uncertainty is preserved and unverified cases are not fabricated into false passes/fails.
2. **Patcher & Optimizer Loop Tests (`tests/test_optimizer_loop.py`):**
   - Surgical patch synthesis across all 4 failure types without full regeneration.
   - Unified diff production and patch hash tracking to prevent cycles.
   - Loop controller execution: max 3 iterations, early stopping on 100%, rollback on regression, checkpoint saving/resumption.
   - Verification of held-out set isolation.
3. **Honest Reporter & End-to-End Multi-Domain Integration (`tests/test_honest_reporter.py`, `tests/test_phase4_end_to_end.py`):**
   - Quality report generation in both Markdown and JSON formats.
   - Verification of per-iteration scorecards and candid failure post-mortems.
   - Live Ollama inference test running optimization loop with real model `llama3.2:3b`.
   - Preservation of all 117 existing regression tests (target: $\ge 140$ total tests passing).
</verification_plan>
