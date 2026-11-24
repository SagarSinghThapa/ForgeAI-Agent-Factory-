# Project State: ForgeAI

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-11-24)

**Core value:** Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.  
**Current focus:** Phase 3 Complete — Ready for Phase 4 discussion and planning (Closed-Loop Critic–Optimizer & Honest Reporting)  

## Current Position

Phase: 3 of 6 (Grounded Evaluation Generator & Independent Multi-Criteria Judge)  
Plan: 3 plans executed and verified in Phase 3 (03-01, 03-02, 03-03)  
Status: Phase 3 Complete (Verified with 117 passing tests, ready for Phase 4)  
Last activity: 2026-11-24 — Phase 3 execution, multi-domain evaluation verification, and test suite completed.  

Progress: [████████░░] 57% (4 of 7 phases completed)

## Performance Metrics

**Velocity:**
- Total plans completed: 12
- Total execution time: 2.0 hours

**By Phase:**

| Phase | Name | Plans | Completed | Status |
|:---:|:---|:---:|:---:|:---:|
| **0** | Architecture, Environment, GSD Setup & Orchestra Reuse Audit | 3 | 3 | **COMPLETE (Passed)** |
| **1** | Document Ingestion, Intake Interviewer & Groundability Guard | 3 | 3 | **COMPLETE (Passed)** |
| **2** | Declarative Agent Generator, Safe Tool Registry & Generic Runner | 3 | 3 | **COMPLETE (Passed)** |
| **3** | Grounded Evaluation Generator & Independent Multi-Criteria Judge | 3 | 3 | **COMPLETE (Passed)** |
| **4** | Closed-Loop Critic–Optimizer & Honest Reporting | 3 | 0 | Pending |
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

---
*State updated: 2026-11-24*
