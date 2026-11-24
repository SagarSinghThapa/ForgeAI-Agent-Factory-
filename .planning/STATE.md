# Project State: ForgeAI

## Project Reference

See: `.planning/PROJECT.md` (updated 2026-11-24)

**Core value:** Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.  
**Current focus:** Phase 6 Complete — Forensic Evaluation Audit, Next.js App Router Reviewer Dashboard, FastAPI REST API & Final Submission Packaging (100% criteria passed, 169/169 tests passing)

## Current Position

Phase: 6 of 6 (Reliability Audit, Reviewer UI & Final Submission)  
Plan: All 4 Phase 6 plans completed (06-01, 06-02, 06-03, 06-04)  
Status: Phase 6 Complete and 100% Verified  
Last activity: 2026-11-24 — Completed forensic demonstration audit (memos + math), implemented FastAPI REST endpoints, built Next.js App Router reviewer dashboard, authored 7 technical documentation files, verified 4th unseen domain (Healthcare Clinic), and passed all 11 OceanAI evaluation criteria.  

Progress: [████████████████████] 100% (7 of 7 phases completed)

## Performance Metrics

**Velocity:**
- Total plans completed: 22
- Total execution time: ~4.5 hours

**By Phase:**

| Phase | Name | Plans | Completed | Status |
|:---:|:---|:---:|:---:|:---:|
| **0** | Architecture, Environment, GSD Setup & Orchestra Reuse Audit | 3 | 3 | **COMPLETE (Passed)** |
| **1** | Document Ingestion, Intake Interviewer & Groundability Guard | 3 | 3 | **COMPLETE (Passed)** |
| **2** | Declarative Agent Generator, Safe Tool Registry & Generic Runner | 3 | 3 | **COMPLETE (Passed)** |
| **3** | Grounded Evaluation Generator & Independent Multi-Criteria Judge | 3 | 3 | **COMPLETE (Passed)** |
| **4** | Closed-Loop Critic–Optimizer & Honest Reporting | 3 | 3 | **COMPLETE (Passed)** |
| **5** | Two Complete Demonstrations & Unseen-Input Acceptance Testing | 3 | 3 | **COMPLETE (Passed)** |
| **6** | Reliability Audit, Reviewer UI & Final Submission Packaging | 4 | 4 | **COMPLETE (Passed)** |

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
- **[2026-11-24] Unattended Factory Orchestrator & CLI:** Single-command headless execution (`forge-factory`) coordinating all 17 lifecycle stages with conservative defaults.
- **[2026-11-24] Atomic Checkpoint Resumption & Lock Guards:** Process resumption from intermediate checkpoints (`orchestrator.resume()`), PID-based lockfile concurrency guard, and clean lock release on fatal failures.
- **[2026-11-24] Complete 19-Artifact Trees for Both Demonstrations:** Demonstration A (HR Leave Policy) and Demonstration B (Maritime Spares Procurement) output all 19 required artifact files including standalone runnable launchers with zero irrelevant tools attached.
- **[2026-11-24] Domain-Agnostic Generalization Acceptance:** Executed factory on third unseen domain (Academic Regulations) without a single line of application source code modification.
- **[2026-11-24] Forensic Evaluation Audit & Mathematical Proof (Plan 06-01):** Mathematically reconciled reported pass rates: 71/78 = 91.0% (Demo A) and 68/76 = 89.5% (Demo B). Analyzed held-out failures (48.0% and 56.0%) identifying root cause as out-of-corpus sci-fi questions vetoed by deterministic refusal checks.
- **[2026-11-24] FastAPI REST Backend Architecture (Plan 06-02):** Built high-performance async REST backend (`forge/api/`) supporting background factory execution, checkpoint restoration, and live agent chat sessions with real citation verification.
- **[2026-11-24] Next.js App Router Reviewer Dashboard (Plan 06-03):** Implemented enterprise maritime-themed UI (`web/`) in React 19 + TypeScript + Tailwind CSS with zero mock data, live stage stepper, groundability inspector, evaluation scorecard, and live chat pane.
- **[2026-11-24] Complete Documentation & 11-Point Verification (Plan 06-04):** Authored all 7 technical markdown documents, created 4th unseen domain (Healthcare Clinic), and verified 100% pass across all 11 OceanAI evaluation criteria (`scripts/verify_submission.py`).
