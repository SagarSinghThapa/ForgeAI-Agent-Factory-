# Project State: ForgeAI

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-11-24)

**Core value:** Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.  
**Current focus:** Phase 4 Complete — Ready for Phase 5 discussion and planning (Two Complete Demonstrations & Unseen-Input Acceptance Testing)  

## Current Position

Phase: 4 of 6 (Closed-Loop Critic–Optimizer & Honest Reporting)  
Plan: 3 plans executed and verified in Phase 4 (04-01, 04-02, 04-03)  
Status: Phase 4 Complete (Verified with 145 passing tests, ready for Phase 5)  
Last activity: 2026-11-24 — Phase 4 execution, multi-domain optimization verification, and honest report generation completed.  

Progress: [██████████] 71% (5 of 7 phases completed)

## Performance Metrics

**Velocity:**
- Total plans completed: 15
- Total execution time: 2.7 hours

**By Phase:**

| Phase | Name | Plans | Completed | Status |
|:---:|:---|:---:|:---:|:---:|
| **0** | Architecture, Environment, GSD Setup & Orchestra Reuse Audit | 3 | 3 | **COMPLETE (Passed)** |
| **1** | Document Ingestion, Intake Interviewer & Groundability Guard | 3 | 3 | **COMPLETE (Passed)** |
| **2** | Declarative Agent Generator, Safe Tool Registry & Generic Runner | 3 | 3 | **COMPLETE (Passed)** |
| **3** | Grounded Evaluation Generator & Independent Multi-Criteria Judge | 3 | 3 | **COMPLETE (Passed)** |
| **4** | Closed-Loop Critic–Optimizer & Honest Reporting | 3 | 3 | **COMPLETE (Passed)** |
| **5** | Two Complete Demonstrations & Unseen-Input Acceptance Testing | 3 | 0 | Pending |
| **6** | Optional Web UI, Reviewer Documentation & Submission Finalization | 2 | 0 | Pending |

## Accumulated Context

### Decisions
- **[2026-11-24] Complete Code Independence:** ForgeAI is standalone in `D:\forge ai\`, zero runtime dependency on Orchestra.
- **[2026-11-24] Audited Component Reuse:** Ported only self-contained utilities: `MCPGateway`, `BaseTool`, path traversal protection, ReDoS safety, and secret scrubbing.
- **[2026-11-24] Explicit State Machine:** Chose lightweight, typed state machine (`forge/core/state_machine.py`) over LangGraph.
- **[2026-11-24] Multi-Layer Security Architecture:** Untrusted data encapsulation (`<untrusted_document>` delimiters), strict tool permission boundaries, and output schema validation.
- **[2026-11-24] Dual Provider Interface & Real Diagnostics:** NVIDIA Nemotron + local Ollama with real connectivity probes. Local model `llama3.2:3b` verified with live inference and structured Pydantic output.
- **[2026-11-24] Multi-Format Provenance Invariant:** PDF (exact 1-indexed page), CSV (exact 1-indexed row), DOCX, TXT. No hallucinated citations.
- **[2026-11-24] Pure-Python BM25 Index:** Okapi BM25 ($k_1=1.5, b=0.75$) with JSON persistence, sub-10ms offline keyword ranking for part numbers and policy codes.
- **[2026-11-24] Strict $\le 5$ Question Intake Ceiling:** Questions must not duplicate facts already in brief; supports unattended execution with conservative defaults.
- **[2026-11-24] Groundability 3-Way Classification & Anti-Hallucination:** Classify into SUPPORTED, PARTIALLY_SUPPORTED, UNSUPPORTED. Never promote unsupported claims into supported scope. Prompt injection isolation via `<untrusted_document>` tags.
- **[2026-11-24] Safe Tool Sandbox & SSRF Defense:** AST-only calculator (no eval/exec), CSV traversal guards, Open-Meteo weather with strict host allowlisting and complete SSRF rejection (IPs, private ranges, non-HTTPS).
- **[2026-11-24] Strict Tool Attachment Guard:** Only attach tools justified by approved requirements; unjustified attachments fail generation.
- **[2026-11-24] Declarative Agent Blueprint & Generic Runner:** Portable versioned JSON AgentDefinition loaded dynamically by AgentRunner with zero domain hardcoding. Lightweight rule-based query expansion for sub-10ms synonym bridging.
- **[2026-11-24] Four-Part Diagnostic Failure Taxonomy:** `retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal` with explicit uncertainty preservation (`confidence=0.0`, `uncertainty_flag=True`) for unverified/timeout cases.
- **[2026-11-24] Surgical Patching & Cycle Defense:** Discrete, auditable mutations to parameters and prompts with unified diffs and SHA-256 checksum tracking, avoiding blind full regeneration.
- **[2026-11-24] Autonomous Optimization Controller:** Strict $\le 3$ iteration ceiling, candidate acceptance gate, automatic rollback on regression or safety breach, and per-iteration checkpointing.
- **[2026-11-24] Isolated Held-Out Validation & Honest Reporting:** Shielded 25% held-out test partition evaluated post-hoc on locked best agent; Markdown and JSON quality reports with candid post-mortems for remaining unresolved gaps.

---
*State updated: 2026-11-24*
