# Project State: ForgeAI

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-11-25)

**Core value:** Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.  
**Current focus:** Phase 10 Complete & Verified — Ready to discuss/plan **Phase 11 (v1.1 Phase 5): ChatGPT-Style Conversational UI**

## Current Position

Milestone: v1.1 (Production-Ready Agent Factory & Conversational Workspace)  
Phase: 10 of 12 (v1.1 Phase 4: Evaluation Integrity & End-to-End Acceptance — Complete)  
Plan: 3 of 3 executed (`10-01`, `10-02`, `10-03`) — Ready for Phase 11  
Status: Phase 10 verified (`10-VERIFICATION.md` — GO for Phase 11)  
Last activity: 2026-11-25 — Executed Phase 10 (`10-01`, `10-02`, `10-03`), verified live Nemotron College Placement acceptance (`college_placement_nemotron_1795616971`, 64 LLM calls), and passed all offline, frontend, browser E2E, demonstration integrity, and secret-scan gates.

Progress (v1.0 Archive): [████████████████████] 100% (7 of 7 phases completed: Phases 0–6)  
Progress (v1.1 Active):  [█████████████░░░░░░░] 67% (4 of 6 phases completed: Phases 7–10 of Phases 7–12)

## Milestone Performance Metrics

### v1.0 Historical Phases (Complete)

| Phase | Name | Plans | Completed | Status |
|:---:|:---|:---:|:---:|:---:|
| **0** | Architecture, Environment, GSD Setup & Orchestra Reuse Audit | 3 | 3 | **COMPLETE (Passed)** |
| **1** | Document Ingestion, Intake Interviewer & Groundability Guard | 3 | 3 | **COMPLETE (Passed)** |
| **2** | Declarative Agent Generator, Safe Tool Registry & Generic Runner | 3 | 3 | **COMPLETE (Passed)** |
| **3** | Grounded Evaluation Generator & Independent Multi-Criteria Judge | 3 | 3 | **COMPLETE (Passed)** |
| **4** | Closed-Loop Critic–Optimizer & Honest Reporting | 3 | 3 | **COMPLETE (Passed)** |
| **5** | Two Complete Demonstrations & Unseen-Input Acceptance Testing | 3 | 3 | **COMPLETE (Passed)** |
| **6** | Reliability Audit, Reviewer UI & Final Submission Packaging | 4 | 4 | **COMPLETE (Passed)** |

### v1.1 Active Phases (Production-Ready Agent Factory & Conversational Workspace)

| Phase | v1.1 Label | Name | Plans | Completed | Status |
|:---:|:---:|:---|:---:|:---:|:---:|
| **7** | v1.1-P1 | Baseline Stabilization | 3 | 3 | **COMPLETE (Passed)** |
| **8** | v1.1-P2 | NVIDIA Nemotron Reliability | 3 | 3 | **COMPLETE (Passed)** |
| **9** | v1.1-P3 | Real Model-Assisted Factory | 3 | 3 | **COMPLETE (Passed)** |
| **10** | v1.1-P4 | Evaluation Integrity & End-to-End Acceptance | 3 | 3 | **COMPLETE (Passed)** |
| **11** | v1.1-P5 | ChatGPT-Style Conversational UI | TBD | 0 | **Pending** |
| **12** | v1.1-P6 | Deployment & Final Release | TBD | 0 | **Pending** |

## Accumulated Context

### v1.0 Decisions (Preserved)
- **[2026-11-24] Complete Code Independence:** ForgeAI is standalone in `D:\forge ai\`, zero runtime dependency on Orchestra.
- **[2026-11-24] Audited Component Reuse:** Ported only self-contained utilities: `MCPGateway`, `BaseTool`, path traversal protection, ReDoS safety, and secret scrubbing.
- **[2026-11-24] Explicit State Machine:** Chose lightweight, typed state machine (`forge/core/state_machine.py`) over LangGraph.
- **[2026-11-24] Multi-Layer Security Architecture:** Untrusted data encapsulation (`<untrusted_document>` delimiters), strict tool permission boundaries, and output schema validation.
- **[2026-11-24] Dual Provider Interface & Real Diagnostics:** NVIDIA Nemotron + local Ollama with real connectivity probes. Local model `llama3.2:3b` verified with live inference and structured Pydantic output.
- **[2026-11-24] Multi-Format Provenance Invariant:** PDF (exact 1-indexed page), CSV (exact 1-indexed row), DOCX, TXT. No hallucinated citations.
- **[2026-11-24] Pure-Python BM25 Index:** Okapi BM25 ($k_1=1.5, b=0.75$) with JSON persistence, sub-10ms offline keyword ranking.
- **[2026-11-24] Strict $\le 5$ Question Intake Ceiling & Groundability 3-Way Classification:** Supported / Partially Supported / Unsupported scope isolation.
- **[2026-11-24] Safe Tool Sandbox, SSRF Defense & Attachment Guard:** AST-only calculator, CSV traversal guards, Open-Meteo allowlisted HTTPS tool.
- **[2026-11-24] Four-Part Diagnostic Taxonomy, Surgical Patching & Isolated Held-Out Validation:** Preserved in `demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic`.
- **[2026-11-24] FastAPI + Next.js App Router Dashboard:** REST API (`forge/api/`) + dark maritime UI (`web/`), verified across commits `e0287ec` and `3496cf9`.

### v1.1 Decisions & Baseline Audit Notes (2026-11-25)
- **[2026-11-25] Uncommitted SameFileError Fix Pending Baseline Commit (Phase 7):** Local working tree contains verified fixes in `forge/api/manager.py`, `forge/api/routes/runs.py`, `forge/factory/orchestrator.py`, `tests/test_new_run_ingestion_safety.py`, and `tests/test_ui_readiness_badges.py`.
- **[2026-11-25] Hosted Primary Provider Strategy (Phase 8):** Prioritize NVIDIA Nemotron (`integrate.api.nvidia.com/v1`) as primary hosted provider with local Ollama for dev; defer Gemini unless NVIDIA fails project criteria.
- **[2026-11-25] Confirmed Architectural Blockers Mapped:** `llm_client=None` on API factory runs (`manager.py`), deprecated `nvidia_model` ID + reasoning-token truncation, `GroundabilityGuard` `format_untrusted_document(source=...)` `TypeError`, blocking `.generate()` in async stages, and `.md`/`.json`/`.yaml` upload-vs-parser mismatch.
