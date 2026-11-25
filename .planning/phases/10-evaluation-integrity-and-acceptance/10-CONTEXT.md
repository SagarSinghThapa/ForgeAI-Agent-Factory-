# Phase 10 (v1.1 Phase 4): Evaluation Integrity & End-to-End Acceptance - Context

**Gathered:** 2026-11-25
**Status:** Ready for planning (`/gsd-plan-phase 10`)

<domain>
## Phase Boundary

Phase 10 independently validates ForgeAI's complete model-assisted agent factory end-to-end on the previously unseen synthetic **College Placement Policy Assistant** corpus (`internship_rules.txt`, `offer_guidelines.txt`, `placement_policy.txt`) using real **NVIDIA Nemotron (`nvidia/nemotron-3.5-lightning-30b-a3b`)** inference, while verifying evaluation integrity, optimizer/judge invariants, exported runnable bundles, and historical demo preservation:

1. Exercise the complete browser-to-factory-to-agent acceptance workflow (`RunLauncher` -> `POST /api/runs` -> 9-stage factory orchestration -> `Control Room` -> `Live Bridge Chat` -> standalone `runnable_agent` execution).
2. Verify `>= 20` genuinely evidence-backed evaluation cases with naturalness, category diversity, zero duplicate questions, zero synthetic/header leakage, and 100% valid `chunk_id` provenance.
3. Verify real `AgentRunner` responses, `SemanticJudge` scoring, deterministic citation/tool/refusal vetoes, frozen `dev` vs `held_out` partition isolation, optimizer iteration limits (`<= 3`), and patch rollback behavior.
4. Verify honest `execution_mode == "model_assisted"`, real `llm_calls_count > 0`, token usage, latencies, and truthful readiness verdicts in `manifest.json` and `quality_report.json`/`.md`.
5. Verify provider timeout, HTTP 429 rate-limit, and `UNVERIFIED` judge failure handling in isolated offline tests, preserve all run/failed-run evidence under `artifacts/runs/`, and keep `artifacts/demonstrations/` 100% untouched.

*(Out of scope for Phase 10: ChatGPT-style conversational UI redesign & interactive clarification UI — Phase 11; durable SQLite persistence & cloud deployment — Phase 12.)*

</domain>

<decisions>
## Implementation Decisions

### 1. Acceptance Fixture, Workflow & Bounded Cost Budget
- **D-01 (Primary Acceptance Corpus):** Use the 3 synthetic TXT files (`internship_rules.txt` 349 B, `offer_guidelines.txt` 343 B, `placement_policy.txt` 316 B) and the College Placement Policy Assistant brief as the unseen acceptance fixture.
- **D-02 (Pre-Run Model Call Estimate & Bounded Budget):**
  - Expected calls for `min_eval_cases=20` (`20` dev + `6` held-out = `26` total cases) and `max_iterations=3`:
    - Intake: `2` calls (`generate_questions_async`, `synthesize_requirements_async`)
    - Groundability: `~5–10` calls (`assess_capability_async` per topic)
    - Optimization (Baseline Iter 0 + up to 3 iterations over 20 dev cases): `~20–36` calls/iteration -> `~80–130` calls (fewer if early-stopped)
    - Held-Out Validation (6 cases evaluated once): `~6–12` calls
    - **Estimated total:** `~95–155` Nemotron calls (~3–6 minutes at ~2.0–2.5s/call).
  - Preceded by a small fast smoke check (`test_live_nemotron_factory_stages_smoke` / health probe) before launching the single full hosted acceptance run.
  - Strictly **one** sequential hosted full evaluation run (`600s` timeout ceiling); **zero** parallel hosted evaluation runs.
- **D-03 (Browser-to-Factory-to-Agent Acceptance Path):** Drive the full College Placement acceptance run end-to-end via Playwright against live FastAPI (`:8000`) and Next.js (`:3000`): fill `RunLauncher` (selecting `nemotron` / `nvidia/nemotron-3.5-lightning-30b-a3b`), upload the 3 TXT files, monitor `Control Room` through all 9 stages, test `Live Bridge Chat` (grounded citations + out-of-scope salary-guarantee refusal), and verify `runnable_agent/` loads and executes cleanly standalone.

### 2. Evaluation Naturalness, Provenance & Partition Isolation
- **D-04 (Automated Evaluation-Quality Assertions):** Verify the generated `evaluation_dataset.json` has `>= 20` total cases (`dev` + `held_out`), zero duplicate questions (case-insensitive normalized), zero synthetic/header tokens (`"SYNTHETIC TEST POLICY"`, `"dataset"`, etc.), 100% valid `chunk_id` references present in `index.json`, category diversity (single-doc, multi-fact, cross-doc, ambiguous/unsupported/refusal), and zero overlap between `cases` (dev) and `held_out_cases`.
- **D-05 (Frozen Splits & Optimizer Invariants):** Confirm `evaluation_dataset.json` splits remain frozen post-Stage 5, `held_out_cases` are evaluated strictly once in Stage 8 (`_run_stage_held_out`), and `OptimizationLoop` enforces `max_iterations <= 3` plus rollback/rejection when a candidate patch does not improve dev pass rate.

### 3. Judge Authority, Honest Telemetry & Failure Preservation
- **D-06 (Deterministic Vetoes Remain Authoritative):** Verify `HybridJudge` enforces `DeterministicJudge` vetoes (`DETERMINISTIC_VETO` -> `FAIL`, `overall_score=0.0`) over `SemanticJudge` whenever citations are unverified, required facts/keywords are missing, unauthorized tools are called, or refusal boundaries are violated.
- **D-07 (Honest Telemetry & Verdict Verification):** Verify `manifest.json` and `quality_report.json`/`.md` from the live College Placement run report `execution_mode == "model_assisted"`, `provider == "nemotron"`, `model_name == "nvidia/nemotron-3.5-lightning-30b-a3b"`, `llm_calls_count > 0` across Intake, Groundability, Optimization, and Held-Out stages, real `llm_latency_ms > 0`, real `token_usage`, `fallback_used == False`, and truthful `readiness_verdict` matching actual executed traces.
- **D-08 (Offline Timeout/Rate-Limit/Rollback Tests & Evidence Preservation):** Verify provider timeouts (`ProviderTimeoutError`), HTTP `429` rate limits (`ProviderRateLimitError`), `UNVERIFIED` judge verdicts (`MODEL_TIMEOUT_OR_UNAVAILABLE`), optimizer `max_iterations` ceiling, and patch rollback in fast offline tests (`@pytest.mark.live_llm` strictly separated from offline suite). Preserve all `artifacts/runs/<run_id>/` directories (including any failed runs) for forensic inspection.

### 4. Historical Preservation & Secret Hygiene
- **D-09 (Zero Demo Changes & Clean Secrets):** `artifacts/demonstrations/demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic` must pass `test_audit_verification.py` and `test_demonstrations.py` with zero Git modifications. `scripts/scan_secrets.py` must report 0 secrets.

</decisions>

<risks>
## Phase 10 Risks & Mitigations

1. **Hosted API Rate Limits / Transient Latency Spikes During 100+ Call Run:** A full 26-case run over 3 optimization iterations executes ~100–155 calls. Running sequentially with Phase 8 bounded retries (`max_retries=2`, capped `Retry-After`) and a 600s Playwright/run timeout mitigates transient 429s; if any stage still exhausts retries, preserve the failed `artifacts/runs/<run_id>/` directory and inspect exact error telemetry rather than masking it.
2. **26-Case Corpus Naturalness Ceiling on 3 Short TXT Files:** The 3 College Placement TXT files total ~1 KB (~12 policy sentences). `EvaluationGenerator` must reach `>= 20` non-duplicate, grounded cases without leaking `"SYNTHETIC TEST POLICY"` headers or generating awkward fragments; inspect generated `evaluation_dataset.json` and `rejection_log.json` explicitly.
3. **Standalone `runnable_agent/` Bundle Execution Without `llm_client`:** Generated `runnable_agent/run.py` constructs `AgentRunner(..., llm_client=None)` for zero-dependency CLI portability, while `AgentRunner` with `get_active_llm_client()` or `resolve_llm_client("nemotron")` exercises live Nemotron. Test both standalone bundle loading/execution and Nemotron-backed `AgentRunner` queries.
4. **Next.js Dev / FastAPI Server Staleness:** Ensure `:8000` (FastAPI) and `:3000` (Next.js after clean `npm run build` if needed) are healthy before Playwright browser acceptance runs.

</risks>

<acceptance_criteria>
## Blocking Acceptance Criteria (Phase 10 Completion Gates)

1. **Offline Evaluation, Optimizer & Failure-Handling Suite (`EVALV11-01`, `EVALV11-02`):**
   - `pytest -m "not live_llm and not browser_e2e"` passes 100% including automated assertions for: question naturalness/non-duplication/provenance, frozen `dev`/`held_out` isolation, `DeterministicJudge` veto precedence, optimizer `<= 3` iteration cap + rollback, provider timeout/`429`/`UNVERIFIED` judge handling.
2. **Full Live College Placement Acceptance Run (`EVALV11-03`, `EVALV11-04`):**
   - Bounded live Nemotron smoke check passes first, followed by one full browser-to-factory-to-agent College Placement Assistant run (`artifacts/runs/<verified_run_id>/`).
   - `evaluation_dataset.json` contains `>= 20` grounded cases (`dev` + `held_out` disjoint, 0 duplicates, 0 synthetic-header leakage, 100% valid `chunk_id`s).
   - `manifest.json` and `quality_report.json` record `execution_mode="model_assisted"`, `provider="nemotron"`, `llm_calls_count > 0` across Intake/Groundability/Optimization/Held-Out, real token counts, and honest pass rates matching traces.
   - `Live Bridge Chat` answers grounded placement questions with verified citations and refuses unsupported salary-guarantee queries; `runnable_agent/` executes standalone cleanly.
3. **Historical Preservation & Security (`EVALV11-05`):**
   - `test_audit_verification.py` & `test_demonstrations.py` pass 100%; `git status -s artifacts/demonstrations/` is empty; `scripts/scan_secrets.py` reports 0 secrets.

</acceptance_criteria>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing Phase 10:**
- `.planning/PROJECT.md`
- `.planning/REQUIREMENTS.md` (`EVALV11-01..05`, lines 166–172)
- `.planning/ROADMAP.md` (`Phase 10 / v1.1 Phase 4`, lines 199–211)
- `.planning/phases/09-real-model-assisted-factory/09-VERIFICATION.md`
- `forge/evaluator/generator.py` & `forge/evaluator/harness.py`
- `forge/optimizer/loop.py` & `forge/optimizer/patcher.py`
- `forge/judge/hybrid.py`, `forge/judge/deterministic.py`, `forge/judge/semantic.py`
- `forge/factory/orchestrator.py` & `forge/reporter/reporter.py`
- `scripts/verify_new_run_e2e.py`
- `artifacts/runs/college_placement_assistant/BRIEF.md` & `documents/*.txt`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `scripts/verify_new_run_e2e.py`: Existing Playwright launcher script for `college_placement_assistant` that fills `RunLauncher`, uploads the 3 TXT files, waits for `All 9 Stages Verified`, checks `Groundability` and Next.js portal cleanliness, and inspects `manifest.json`.
- `forge/evaluator/generator.py`: Already filters `"synthetic"`, `"dataset"`, incomplete topic fragments, and polarity mismatches, and splits `cases` vs `held_out_cases`.
- `forge/optimizer/loop.py`: Enforces `min(max(1, max_iterations), 3)` and tracks `accepted_patches`, `rejected_patches`, and `applied_checksums`.

### Gaps to Address in Phase 10 Planning
- `scripts/verify_new_run_e2e.py` currently uses a `30000`ms (30s) timeout for `All 9 Stages Verified` (built for deterministic-only runs) and does not yet assert `execution_mode == "model_assisted"`, `llm_calls_count > 0`, `Live Bridge Chat` grounded citations + salary-guarantee refusal, evaluation dataset naturalness/provenance, or standalone `runnable_agent/` execution.
- Offline test coverage should explicitly cover optimizer patch rollback on score regression and `UNVERIFIED` judge handling under mocked timeouts/rate limits.

</code_context>

<specifics>
## Specific Ideas

- Keep `artifacts/runs/college_placement_assistant/` preserved as-is; launch the new Phase 10 acceptance run under a fresh timestamped `run_id` (e.g., `college_placement_nemotron_<timestamp>`), and preserve all generated artifacts (or failed run evidence if an error occurs) under `artifacts/runs/` (gitignored).

</specifics>

<deferred>
## Deferred Ideas

- **ChatGPT-Style Conversational Workspace & Interactive Clarification UI (`UI-01..05`):** Strictly **Phase 11**.
- **Durable SQLite Persistence & Cloud Deployment Hardening (`DEPLOY-01..04`):** Strictly **Phase 12**.

</deferred>

---

*Phase: 10-evaluation-integrity-and-acceptance*
*Context gathered: 2026-11-25*
