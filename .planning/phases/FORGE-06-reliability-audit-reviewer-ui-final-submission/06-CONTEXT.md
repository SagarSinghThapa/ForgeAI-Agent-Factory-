# Phase 6: Reliability Audit, Reviewer UI & Final Submission — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 6 delivers the final submission package for the OceanAI Junior GenAI Engineer recruitment assignment:
1. Forensic audit and verification of all evaluation results across Demonstration Packages A & B.
2. Independent explanation and transparent post-mortems for all development and held-out test failures without artificial score inflation.
3. Lightweight, responsive Streamlit reviewer interface (`forge/ui/app.py`) with restrained maritime styling connecting directly to live backend services.
4. Comprehensive reviewer documentation suite (`README.md`, `ARCHITECTURE.md`, `EVALUATION_METHODOLOGY.md`, `LIMITATIONS.md`, `REVIEWER_GUIDE.md`, `REQUIREMENTS_TRACEABILITY.md`, `SECURITY.md`).
5. Automated OceanAI recruitment review simulation (`scripts/verify_submission.py`) executing a clean end-to-end acceptance test on a previously unseen domain.
</domain>

<decisions>
## Implementation Decisions

### Priority 1: Evaluation Integrity Audit & Scoring Rectification
- **D-01 (Audit Protocol):** Inspect both demonstration directories (`artifacts/demonstrations/demo_a_hr_policy` and `demo_b_maritime_spares`). Recompute pass rates directly from individual evaluation case traces.
- **D-02 (Candid Reporting):** Preserve genuine scores without fabrication. If judge false negatives or semantic evaluation gaps exist, write transparent forensic post-mortems in the Quality Reports explaining the exact root cause (e.g. conversational brevity vs. exhaustive listing, multi-hop keyword matching).
- **D-03 (Judge Defect Policy):** If a genuine judge logic defect is proven, implement the fix test-first with unit tests, rerun evaluations, and disclose both baseline and corrected scorecards transparently in `EVALUATION_REPORT.md`.
- **D-04 (Artifact & SHA-256 Verification):** Verify that all 19 mandatory files exist in both demonstration folders, validate SHA-256 hashes against `manifest.json`, and confirm that standalone `runnable_agent/run.py` bundles launch and answer queries directly from disk.

### Priority 2: Clean Environment & Zero-Key Reproducibility
- **D-05 (Dual-Path Execution):** Provide dual-path support for reviewers:
  - Primary path: Local Ollama with `llama3.2:3b` for live neural inference.
  - Fallback path: Pure-Python deterministic engine for reviewers running in constrained or CPU-only environments without Ollama.
- **D-06 (No Leaked Secrets):** Ensure zero API keys, personal credentials, or local environment paths are committed. Validate that `forge` runs with complete independence from the Orchestra repository.

### Priority 3: Lightweight Reviewer UI Architecture
- **D-07 (Streamlit Standalone Application):** Build a standalone Streamlit UI (`forge/ui/app.py`) launchable via `python -m forge.ui.app` or `streamlit run forge/ui/app.py`.
- **D-08 (Zero Simulated Data):** Every widget, scorecard, and graph must connect directly to live backend models (`AgentFactoryOrchestrator`, `HonestReporter`, `AgentRunner`, `BM25Index`). No mock data or decorative placeholders.
- **D-09 (Restrained Maritime Aesthetic):** Visual design adopts a clean, technical maritime palette: deep navy (`#0B1D3A`), ocean slate (`#1E3A5F`), mist gray (`#F4F7F9`), and crisp monospace metrics display.
- **D-10 (Key Tabs):**
  1. *Factory Control Room:* Brief input, document upload, live stage progress tracker with error recovery state.
  2. *Corpus & Groundability:* Indexed chunks, BM25 keyword inspection, 3-way groundability assessment breakdown.
  3. *Agent Blueprint:* Declarative JSON inspector, system prompt, attached tools, and refusal boundaries.
  4. *Evaluation & Optimization:* Test case explorer, baseline vs. final dev vs. held-out comparative scorecards, optimization diffs.
  5. *Quality Report & Post-Mortems:* Rendered Markdown report, readiness verdict pill, failure forensic deep-dive.
  6. *Interactive Agent Chat:* Live conversational testing with real citation expansion and boundary refusal verification.

### Priority 4: Complete Technical Documentation Suite
- **D-11 (Required Documentation Files):**
  - `README.md`: High-level recruitment overview, quick start, architecture diagram, reproduction in $\le 3$ commands.
  - `ARCHITECTURE.md`: Technical deep-dive into the 17-stage lifecycle, AST calculator security, hybrid retrieval, and critic-optimizer.
  - `EVALUATION_METHODOLOGY.md`: Detailed explanation of the 7-category evaluation taxonomy, deterministic vetoes, held-out isolation, and pass rate calculations.
  - `LIMITATIONS.md`: Honest engineering disclosures (3B model parameter constraints, BM25 keyword boundaries, multi-hop reasoning limits).
  - `REVIEWER_GUIDE.md`: Step-by-step evaluator instructions for verifying demonstrations, running the UI, and testing unseen inputs.
  - `REQUIREMENTS_TRACEABILITY.md`: 100% matrix mapping all 36 OceanAI requirements to source files, tests, and artifacts.
  - `SECURITY.md`: Path traversal protection, SSRF defense, prompt injection isolation, AST calculator sandboxing.

### Priority 5: Final Submission Simulation
- **D-12 (Automated Acceptance Harness):** Provide `scripts/verify_submission.py` simulating OceanAI's live technical review:
  - Ingests an unseen fourth domain (Healthcare Clinic Scheduling).
  - Executes unattended factory generation under 5 intake questions.
  - Verifies $\ge 20$ evaluation cases and $\le 3$ optimization iterations.
  - Verifies grounded execution and refusal boundary triggers.
  - Outputs a clear terminal report summarizing compliance with all OceanAI requirements.
</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing:**
- `artifacts/demonstrations/demo_a_hr_policy/manifest.json`: Demonstration A artifact manifest and stage metrics.
- `artifacts/demonstrations/demo_b_maritime_spares/manifest.json`: Demonstration B artifact manifest and stage metrics.
- `forge/factory/orchestrator.py`: Central 17-stage factory pipeline.
- `forge/reporter/reporter.py`: Quality report generator and held-out validation runner.
- `forge/runner/runner.py`: Runtime agent execution engine.
- `.planning/REQUIREMENTS.md`: Complete OceanAI requirements inventory.
- `.planning/ROADMAP.md`: Project roadmap and phase goals.
</canonical_refs>
