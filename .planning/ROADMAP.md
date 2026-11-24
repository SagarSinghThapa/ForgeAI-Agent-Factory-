# Roadmap: ForgeAI

## Overview

ForgeAI transforms from an empty repository into a production-grade autonomous agent factory over seven disciplined, sequentially verified phases. Each phase delivers a complete vertical capability backed by automated tests, verification evidence, and a clean Git checkpoint.

---

## Phases Summary

- [ ] **Phase 0: Architecture, Environment, GSD Setup & Orchestra Reuse Audit** — Initialize project foundations, `.venv`, dependencies, dual LLM provider client, security guards, and baseline test suite.
- [ ] **Phase 1: Document Ingestion, Intake Interviewer & Groundability Guard** — Ingest multi-format documents, chunk/index corpus, conduct $\le 5$ question intake dialogue, and flag unsupported requirements.
- [ ] **Phase 2: Declarative Agent Generator, Safe Tool Registry & Generic Runner** — Synthesize agent definitions, enforce strict tool registry policy, and implement generic chat execution engine.
- [ ] **Phase 3: Grounded Evaluation Generator & Independent Multi-Criteria Judge** — Auto-generate $\ge 20$ evidence-backed test cases and build a debiased, deterministic-augmented automated judge.
- [ ] **Phase 4: Closed-Loop Critic–Optimizer & Honest Reporting** — Classify failure modes, apply targeted patches ($\le 3$ iterations), maintain mutation logs, and generate honest scorecards.
- [ ] **Phase 5: Two Complete Demonstrations & Unseen-Input Acceptance Testing** — Execute and commit full artifacts for HR Policy and Maritime Spares assistants; verify unattended execution on unseen brief.
- [ ] **Phase 6: Optional Web UI, Reviewer Documentation & Submission Finalization** — Package lightweight UI (FastAPI/Streamlit), finalize architecture docs, and prepare submission repository.

---

## Phase Details

### Phase 0: Architecture, Environment, GSD Setup & Orchestra Reuse Audit
**Goal**: Establish reproducible workspace foundations, virtual environment, dependencies, dual LLM client (NVIDIA Nemotron + Ollama fallback), port Orchestra tool gateway and security hardening modules, and establish automated test runner.  
**Depends on**: Nothing (Initial Phase)  
**Requirements**: Foundational for all requirements  
**Success Criteria** (what must be TRUE):
  1. Python virtual environment `.venv` is created and all core dependencies (`fastapi`, `pydantic`, `pytest`, `httpx`, `langgraph`, `numpy`, `jsonschema`) install cleanly.
  2. Dual LLM client connects to NVIDIA Nemotron API when configured, and falls back gracefully to local Ollama with zero code changes.
  3. Reused Orchestra security modules (`resolve_safe_path`, ReDoS regex checking, prompt injection scrubbing, argument size limiting) are ported into `forge/core/security/` and pass 100% of ported tests.
  4. Baseline test harness (`pytest`) executes cleanly with zero failures.  
**Plans**: 3 plans
- [ ] 00-01: Python environment setup, dependency manifest, `.env.example`, and directory scaffolding (`forge/core`, `forge/agents`, `forge/tools`, `tests`).
- [ ] 00-02: Configurable LLM client abstraction supporting hosted NVIDIA Nemotron and local Ollama with retry/fallback logic.
- [ ] 00-03: Port and adapt Orchestra `MCPGateway` and security hardening components with automated unit tests.

---

### Phase 1: Document Ingestion, Intake Interviewer & Groundability Guard
**Goal**: Build the document parsing, chunking, and indexing pipeline; create the $\le 5$ question intake interviewer; and implement the groundability guard that halts hallucinated requirements before agent generation.  
**Depends on**: Phase 0  
**Requirements**: INTAKE-01, INTAKE-02, INTAKE-03, INTAKE-04, GUARD-01, GUARD-02, GUARD-03  
**Success Criteria** (what must be TRUE):
  1. Document ingestion cleanly extracts text and chunk metadata from PDF, CSV, TXT, and DOCX files.
  2. Intake interviewer analyzes a brief + document corpus and asks $\le 5$ clarifying questions via CLI/API.
  3. Groundability guard cross-references requirements against extracted facts and flags unsupported claims with zero false hallucinations.
  4. Structured requirements contract (`scope`, `audience`, `tone`, `must-answer topics`, `must-refuse topics`) is generated and passes Pydantic schema validation.  
**Plans**: 3 plans
- [x] 01-01: Document ingestion engine (PDF, CSV, TXT, DOCX) with chunking, metadata extraction, and pure-Python BM25 indexing.
- [x] 01-02: Intake interviewer module with question synthesis (<= 5 questions), brief deduplication, and unattended dialogue loop.
- [x] 01-03: Groundability guard and requirements contract synthesizer with anti-hallucination, prompt injection defense, and checkpoint approval gate.

---

### Phase 2: Declarative Agent Generator, Safe Tool Registry & Generic Runner
**Goal**: Generate complete declarative agent specifications (system prompt, retrieval params, tools, output contract); implement safe tool registry; and deliver a generic runtime runner that executes generated agents.  
**Depends on**: Phase 1  
**Requirements**: GEN-01, GEN-02, GEN-03, GEN-04, TOOL-01, TOOL-02, TOOL-03, TOOL-04, RUN-01, RUN-02, RUN-03  
**Success Criteria** (what must be TRUE):
  1. Agent generator outputs valid declarative YAML/JSON defining system prompts, retrieval parameters, tool bindings, and output schemas.
  2. Tool registry exposes `csv_lookup`, `calculator`, `public_weather_api`, and `current_datetime` with schema validation and security bounds.
  3. Strict tool attachment guard ensures agents only receive tools justified by requirements (e.g., HR agent attaching weather tool fails generation).
  4. Generic agent runner loads any generated definition and executes live queries against retrieval indices and tools via interactive CLI.  
**Plans**: 3 plans
- [x] 02-01: Safe tool registry implementation with schema validation, execution timeouts, and path traversal guards.
- [x] 02-02: Declarative agent generator synthesizing system prompt, retrieval params, and tool bindings with tool selection policy.
- [x] 02-03: Generic agent runtime engine and CLI interactive chat runner.

---

### Phase 3: Grounded Evaluation Generator & Independent Multi-Criteria Judge
**Goal**: Build the synthetic evaluation generator creating $\ge 20$ evidence-backed test cases directly from documents, and implement an independent automated judge combining LLM debiasing with deterministic factual assertions.  
**Depends on**: Phase 2  
**Requirements**: EVAL-01, EVAL-02, EVAL-03, EVAL-04, JUDGE-01, JUDGE-02, JUDGE-03, JUDGE-04, JUDGE-05  
**Success Criteria** (what must be TRUE):
  1. Evaluation generator automatically produces $\ge 20$ grounded test cases across answerable, out-of-scope (refusal), and edge-case categories.
  2. All generation prompts and chunk source citations are committed and reproducible.
  3. Automated judge evaluates agent responses across factual correctness, grounding, expected refusals, and tool calling validity.
  4. Judge implements bias mitigation (position swap, length debiasing) paired with deterministic regex/string containment checks.  
**Plans**: 3 plans
- [ ] 03-01: Grounded evaluation case generator producing balanced 20+ test sets with citation grounding.
- [ ] 03-02: Deterministic verification assertions (exact fact containment, citation checking, refusal pattern matching).
- [ ] 03-03: Model-based independent judge with debiasing defenses and structured verdict reporting.

---

### Phase 4: Closed-Loop Critic–Optimizer & Honest Reporting
**Goal**: Implement the critic–optimizer feedback loop classifying evaluation failures, applying surgical configuration/prompt patches ($\le 3$ iterations), and generating unvarnished scorecards and honest reports.  
**Depends on**: Phase 3  
**Requirements**: OPT-01, OPT-02, OPT-03, OPT-04, REP-01, REP-02, REP-03  
**Success Criteria** (what must be TRUE):
  1. Critic categorizes all evaluation failures into `retrieval miss`, `prompt defect`, `hallucination`, `wrong refusal`.
  2. Optimizer applies targeted adjustments to prompts or retrieval parameters without blind full regeneration.
  3. Loop halts after a maximum of 3 iterations or when evaluation criteria are satisfied.
  4. Final output includes complete mutation logs, iteration scorecards, and a candid quality report explaining remaining failures.  
**Plans**: 3 plans
- [ ] 04-01: Evaluation failure classifier and diagnostic taxonomy mapping.
- [ ] 04-02: Targeted surgical optimizer with iteration controller ($\le 3$ iterations) and diff logger.
- [ ] 04-03: Honest quality reporter and multi-iteration comparative scorecard generator.

---

### Phase 5: Two Complete Demonstrations & Unseen-Input Acceptance Testing
**Goal**: Execute and document the full end-to-end agent generation loop on two distinct domains (HR Policy Assistant & Maritime Spares Assistant), and verify unattended execution on an unseen brief.  
**Depends on**: Phase 4  
**Requirements**: DEMO-01, DEMO-02, DEMO-03  
**Success Criteria** (what must be TRUE):
  1. Demonstration Run A (HR Policy Assistant) completes end-to-end; all artifacts (requirements, definition, eval cases, scorecards, report) are committed in full.
  2. Demonstration Run B (Maritime Spare-Parts Assistant) completes end-to-end over CSV catalogue + supplier PDFs; all artifacts are committed in full.
  3. Factory executes completely unattended on a mock unseen brief without human intervention or failure.  
**Plans**: 3 plans
- [ ] 05-01: Demo Run A execution: HR Policy Assistant with synthetic HR corpus and committed artifacts.
- [ ] 05-02: Demo Run B execution: Maritime Spares Assistant with catalogue CSV + supplier PDFs and committed artifacts.
- [ ] 05-03: Headless unattended test harness verifying execution on unseen briefs and documents.

---

### Phase 6: Optional Web UI, Reviewer Documentation & Submission Finalization
**Goal**: Deliver an optional lightweight web UI (FastAPI/Streamlit) for factory orchestration and agent interaction, write comprehensive documentation, and prepare the final recruitment submission package.  
**Depends on**: Phase 5  
**Requirements**: STRETCH-01, STRETCH-02, STRETCH-03, STRETCH-04 (bonus items)  
**Success Criteria** (what must be TRUE):
  1. Complete reviewer documentation (`README.md`, `ARCHITECTURE.md`, `EVALUATION_REPORT.md`) provides clear step-by-step reproduction instructions.
  2. (Optional) Lightweight web UI launches and permits entering a brief, uploading documents, running the factory, and chatting with the produced agent.
  3. Final verification test suite passes 100%; final submission Git checkpoint tagged.  
**Plans**: 2 plans
- [ ] 06-01: Optional lightweight web UI (FastAPI + Streamlit) for factory runs and live agent chat.
- [ ] 06-02: Final documentation package, reproduction guide, and submission verification checkpoint.

---
*Roadmap generated under GSD Project Initialization: 2026-11-24*
