# ForgeAI — The Agent That Builds Agents

## What This Is

ForgeAI is an autonomous agent factory that accepts an unseen one-paragraph business brief and a folder of documents, and unattendedly produces a working, tested, optimized declarative AI agent accompanied by an honest, evidence-based quality report. It serves as the official submission for the OceanAI Junior GenAI Engineer campus recruitment assignment.

## Core Value

Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.

## Requirements

### Validated (Milestone v1.0 — Complete)
- [x] **v1.0 Foundation (Phases 0–6):** Ingestion, Intake Interviewer, Groundability Guard, Declarative Generator, Safe Tool Registry, Generic Runner, Grounded Eval Generator, Hybrid Judge, Critic-Optimizer, Honest Reporter, Demo A/B/C, FastAPI + Next.js Reviewer UI (`e0287ec`, `3496cf9`).

### Active (Milestone v1.1 — Production-Ready Agent Factory & Conversational Workspace)
- **Milestone Objective:** Transform ForgeAI into a reliable, genuinely model-assisted agent factory using NVIDIA Nemotron as the primary hosted provider (with local Ollama preserved for development), honest execution-mode disclosure, a ChatGPT-style conversational agent-building workspace, and reproducible cloud deployment.
- **v1.1 Core Deliverables:**
  - Clean Git baseline with `SameFileError` fix and upload/parser extension alignment (`Phase 7 / v1.1-P1`).
  - Hardened NVIDIA Nemotron client (validated live catalog model ID, `reasoning_content` token budgeting, structured JSON, bounded retries) (`Phase 8 / v1.1-P2`).
  - End-to-end async LLM provider injection from Next.js -> FastAPI -> `AgentFactoryOrchestrator` -> `IntakeInterviewer`, `GroundabilityGuard`, `AgentRunner`, and `SemanticJudge` with strict execution-mode honesty (`Phase 9 / v1.1-P3`).
  - Separated offline vs live inference suites and genuine model-assisted College Placement Assistant E2E verification (`Phase 10 / v1.1-P4`).
  - ChatGPT-style conversational workspace (sidebar history, new-agent flow, attachments, model selection, <=5-question clarification dialogue, live factory telemetry, citations, evals, and advanced reviewer views) (`Phase 11 / v1.1-P5`).
  - Durable background persistence, CORS/upload/rate-limit/secret hardening, and verified cloud deployment of Next.js + FastAPI (`Phase 12 / v1.1-P6`).

### Active v1.0 Baseline Specs (Historical Reference)
- [ ] **INTAKE-01**: Ingest multi-format documents (PDF, CSV, TXT, DOCX) and extract clean structured text with chunk metadata.
- [ ] **INTAKE-02**: Analyze brief + documents and ask at most 5 targeted clarifying questions via interactive CLI/API dialogue.
- [ ] **INTAKE-03**: Synthesize answers into a structured requirements contract (`scope`, `audience`, `tone`, `must-answer topics`, `must-refuse topics`).
- [ ] **GUARD-01**: Execute groundability guard against indexed document facts, explicitly flagging unsupported requirements at the intake stage.
- [ ] **GEN-01**: Synthesize declarative agent definition YAML/JSON (system prompt, chunking/retrieval parameters, tool selection, output contract).
- [ ] **TOOL-01**: Maintain a safe tool registry (`csv_lookup`, `calculator`, `public_weather_api`, `current_datetime`) with schema validation.
- [ ] **TOOL-02**: Enforce strict tool selection policy (attach only tools justified by the brief; reject irrelevant tools).
- [ ] **EVAL-01**: Auto-generate at least 20 diverse evaluation cases directly from documents (answerable, out-of-scope, cross-document edge cases).
- [ ] **EVAL-02**: Commit and version all eval generation prompts and source grounding citations.
- [ ] **JUDGE-01**: Execute automated multi-criteria evaluation (grounding, factual correctness, expected refusal, tool calling validity).
- [ ] **JUDGE-02**: Mitigate LLM judge failure modes (position bias, self-preference, verbosity bias) with deterministic factual checks.
- [ ] **OPT-01**: Categorize evaluation failures into standard taxonomy (`retrieval miss`, `prompt defect`, `hallucination`, `wrong refusal`).
- [ ] **OPT-02**: Apply targeted surgical optimizations to prompt or retrieval configurations (max 3 iterations) without blind regenerations.
- [ ] **OPT-03**: Maintain immutable iteration logs capturing what changed, why, targeted failures, and score deltas.
- [ ] **REP-01**: Produce an honest, unvarnished quality report and per-iteration scorecard detailing passing rates and remaining failure modes.
- [ ] **RUN-01**: Provide a minimal generic chat runner (CLI / lightweight UI) capable of loading and executing any generated agent definition.
- [ ] **DEMO-01**: Execute and commit full end-to-end artifacts for Run A: HR Policy Assistant (PDFs).
- [ ] **DEMO-02**: Execute and commit full end-to-end artifacts for Run B: Maritime Spare-Parts Procurement Assistant (CSV catalogue + supplier PDFs).
- [ ] **DEMO-03**: Verify headless unattended execution on a simulated unseen test brief and document set.

### Out of Scope
- Multi-tenant enterprise SaaS infrastructure (OAuth2, billing, distributed workers) — adds unnecessary operational overhead within a 72-hour deadline.
- Proprietary closed-source vector databases (Pinecone, Weaviate Cloud) — system must remain reproducible and locally testable with SQLite and FAISS/BM25.
- Hardcoded domain heuristics for HR or Maritime Spares — factory must operate entirely via generalized prompt synthesis and document groundability.

## Context

- **Recruitment Assignment:** OceanAI Junior GenAI Engineer Campus Recruitment ("The Agent That Builds Agents").
- **Deadline:** 3 Days (72 Hours) — hard time-boxed execution.
- **Reference Architecture:** Read-only inspection of existing `SagarSinghThapa/Orchestra` repository. Reusable assets identified:
  - Tool execution gateway (`MCPGateway`, `BaseTool`, schema validation, timeouts, payload limits).
  - Security hardening (path traversal protection `resolve_safe_path`, ReDoS prevention, prompt injection scrubbing).
  - LangGraph / StateGraph architectural patterns (typed state dictionaries, curried node factories, error boundaries).
- **Target LLM:** Configurable dual provider: NVIDIA Nemotron (`nvidia/llama-3.1-nemotron-70b-instruct` or compatible) via hosted endpoint, with local Ollama-compatible fallback.

## Constraints

- **Timeline:** 72 hours total duration; strict phased delivery and verification checkpoints.
- **Model Reliability:** Pipeline must operate reliably on small/medium open models without infinite loops or hallucinations.
- **Optimization Limit:** Maximum 3 optimization cycles per generation run.
- **Honesty Principle:** Evaluation results must be genuine. Fabricating scores, mock passes, or claiming false 100% accuracy is disqualifying.
- **Security:** Strict sandboxing: zero arbitrary code execution, path traversal guards on document access, prompt injection neutralization.

## Key Decisions

| Decision | Rationale | Outcome |
|:---|:---|:---:|
| **Language & Backend: Python 3.11 + FastAPI + Pydantic v2** | Standard for high-throughput GenAI pipelines, robust schema validation, native async IO | Pending Phase 0 |
| **State Machine: Explicit LangGraph / Typed State Graph** | Ensures deterministic phase transitions, inspectable state, and reproducible iteration loops | Pending Phase 0 |
| **Dual LLM Client: NVIDIA Hosted + Ollama Local Fallback** | Guarantees pipeline execution regardless of local GPU availability or network rate limits | Pending Phase 0 |
| **Retrieval: Hybrid FAISS + BM25 with SQLite Metadata** | Minimal dependencies, offline capability, high precision for factual grounding | Pending Phase 1 |
| **Reuse Orchestra MCPGateway & Hardening** | Saves 8+ hours of boilerplate tool registry and security vulnerability engineering | Pending Phase 0 |

---
*Last updated: 2026-11-25 during GSD Milestone v1.1 Initialization (preserving v1.0 history)*
