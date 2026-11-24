# Phase 6: Reliability Audit, Reviewer UI & Final Submission — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 6 delivers the final submission package for the OceanAI Junior GenAI Engineer recruitment assignment:
1. Forensic audit and verification of all evaluation results across Demonstration Packages A & B.
2. Independent explanation and transparent post-mortems for all development and held-out test failures without artificial score inflation.
3. Clean, decoupled FastAPI backend (`forge/api/`) providing minimal, secure REST endpoints for factory runs, groundability, evaluation artifacts, and live agent chat.
4. Professional, responsive React-based enterprise dashboard built with Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui patterns, and Lucide icons.
5. Comprehensive reviewer documentation suite (`README.md`, `ARCHITECTURE.md`, `EVALUATION_METHODOLOGY.md`, `LIMITATIONS.md`, `REVIEWER_GUIDE.md`, `REQUIREMENTS_TRACEABILITY.md`, `SECURITY.md`).
6. Automated OceanAI recruitment review simulation (`scripts/verify_submission.py`) executing a clean end-to-end acceptance test on a previously unseen domain.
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

### Priority 3: FastAPI Backend & React / Next.js Enterprise Reviewer Dashboard
- **D-07 (FastAPI Backend API):** Implement minimal, high-fidelity REST API (`forge/api/app.py`, `forge/api/routes/`) exposing:
  - `GET /api/runs`: List historical runs with summaries.
  - `POST /api/runs`: Upload brief + documents to trigger unattended factory run.
  - `GET /api/runs/{run_id}`: Live stage execution status and telemetry (supports polling).
  - `GET /api/runs/{run_id}/groundability`: Groundability audit report.
  - `GET /api/runs/{run_id}/agent`: Declarative JSON definition.
  - `GET /api/runs/{run_id}/evaluation`: Evaluation dataset, dev & held-out results.
  - `GET /api/runs/{run_id}/report`: Markdown and JSON quality reports.
  - `POST /api/runs/{run_id}/chat`: Real live multi-turn agent execution with citations and refusal boundaries.
- **D-08 (Zero Simulated Data):** Every API endpoint and frontend view connects to real filesystem artifacts and genuine `AgentFactoryOrchestrator` / `AgentRunner` instances. Strictly no mocked responses, simulated progress bars, or placeholder metrics.
- **D-09 (Next.js App Router & Styling):** Built under `web/` with Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui component patterns, and Lucide icons.
  - Visual theme: Restrained maritime palette (deep navy `#0B1D3A`, ocean slate `#1E3A5F`, ice blue `#E0F2FE`, mist gray `#F8FAFC`).
  - Core views:
    1. *Dashboard & Run History:* Global runs table, health stats, quick demo launchers.
    2. *Control Room & Live Pipeline:* Active run stage tracker with latency badges and checkpoint resumption controls.
    3. *Groundability & Evidence Explorer:* Chunk provenance table, BM25 search, 3-way requirement status cards.
    4. *Agent Blueprint:* Interactive JSON tree viewer, prompt editor preview, attached tools, and refusal pills.
    5. *Evaluation & Optimization Matrix:* Categorized test case explorer, comparative baseline vs. dev vs. held-out scorecards, surgical patch unified diffs.
    6. *Quality Reports:* Formatted markdown report, readiness verdict pill, forensic failure post-mortem accordions.
    7. *Interactive Agent Chat:* Chat stream with verified source citation badges, excerpt preview drawer, and refusal alerts.

### Priority 4: Complete Technical Documentation Suite
- **D-10 (Required Documentation Files):**
  - `README.md`: High-level recruitment overview, quick start, architecture diagram, reproduction in $\le 3$ commands.
  - `ARCHITECTURE.md`: Technical deep-dive into the 17-stage lifecycle, AST calculator security, hybrid retrieval, and critic-optimizer.
  - `EVALUATION_METHODOLOGY.md`: Detailed explanation of the 7-category evaluation taxonomy, deterministic vetoes, held-out isolation, and pass rate calculations.
  - `LIMITATIONS.md`: Honest engineering disclosures (3B model parameter constraints, BM25 keyword boundaries, multi-hop reasoning limits).
  - `REVIEWER_GUIDE.md`: Step-by-step evaluator instructions for verifying demonstrations, running the UI, and testing unseen inputs.
  - `REQUIREMENTS_TRACEABILITY.md`: 100% matrix mapping all 36 OceanAI requirements to source files, tests, and artifacts.
  - `SECURITY.md`: Path traversal protection, SSRF defense, prompt injection isolation, AST calculator sandboxing.

### Priority 5: Final Submission Simulation
- **D-11 (Automated Acceptance Harness):** Provide `scripts/verify_submission.py` simulating OceanAI's live technical review:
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
