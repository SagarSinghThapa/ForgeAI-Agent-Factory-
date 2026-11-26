# Project State: ForgeAI

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-11-25)

**Core value:** Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.  
**Current focus:** Phase 11 Context Gathered — Ready to plan **Phase 11 (v1.1 Phase 5): ChatGPT-Style Conversational UI**

## Current Position

Milestone: v1.1 (Production-Ready Agent Factory & Conversational Workspace)  
Phase: 11 of 12 (v1.1 Phase 5: ChatGPT-Style Conversational UI — Complete)  
Plan: 4 of 4 executed (`11-01`, `11-02`, `11-03`, `11-04`) — Ready for Phase 12  
Status: Phase 11 verified (`11-VERIFICATION.md` — GO for Phase 12)  
Last activity: 2026-11-26 — Executed Phase 11 (`2e94fa4`, `5b2d2eb`, `b174c26`, `e56f00b`), verified all 15 Stitch screens (`projects/5250438811249668813`), 13 Playwright E2E tests (`390/768/1024/1440px`), 236 offline tests, and live Nemotron recruiter journey (`college_placement_p11_1795692589`).

Progress (v1.0 Archive): [████████████████████] 100% (7 of 7 phases completed: Phases 0–6)  
Progress (v1.1 Active):  [█████████████████░░░] 83% (5 of 6 phases completed: Phases 7–11 of Phases 7–12)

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
| **11** | v1.1-P5 | ChatGPT-Style Conversational UI | 4 | 4 | **COMPLETE (Passed)** |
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
