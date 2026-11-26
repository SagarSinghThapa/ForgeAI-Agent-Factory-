# Roadmap: ForgeAI

## Overview

ForgeAI transforms from an empty repository into a production-grade autonomous agent factory over seven disciplined, sequentially verified phases. Each phase delivers a complete vertical capability backed by automated tests, verification evidence, and a clean Git checkpoint.

---

## Phases Summary

- [x] **Phase 0: Architecture, Environment, GSD Setup & Orchestra Reuse Audit** — Initialize project foundations, `.venv`, dependencies, dual LLM provider client, security guards, and baseline test suite.
- [x] **Phase 1: Document Ingestion, Intake Interviewer & Groundability Guard** — Ingest multi-format documents, chunk/index corpus, conduct $\le 5$ question intake dialogue, and flag unsupported requirements.
- [x] **Phase 2: Declarative Agent Generator, Safe Tool Registry & Generic Runner** — Synthesize agent definitions, enforce strict tool registry policy, and implement generic chat execution engine.
- [x] **Phase 3: Grounded Evaluation Generator & Independent Multi-Criteria Judge** — Auto-generate $\ge 20$ evidence-backed test cases and build a debiased, deterministic-augmented automated judge.
- [x] **Phase 4: Closed-Loop Critic–Optimizer & Honest Reporting** — Classify failure modes, apply targeted patches ($\le 3$ iterations), maintain mutation logs, and generate honest scorecards.
- [x] **Phase 5: Two Complete Demonstrations & Unseen-Input Acceptance Testing** — Execute and commit full artifacts for HR Policy and Maritime Spares assistants; verify unattended execution on unseen brief.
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
- [x] 03-01: Grounded evaluation case generator producing balanced 20+ test sets with citation grounding.
- [x] 03-02: Deterministic verification assertions (exact fact containment, citation checking, refusal pattern matching).
- [x] 03-03: Model-based independent judge with debiasing defenses and structured verdict reporting.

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
- [x] 04-01: Evaluation failure classifier and diagnostic taxonomy mapping.
- [x] 04-02: Targeted surgical optimizer with iteration controller (<= 3 iterations) and diff logger.
- [x] 04-03: Honest quality reporter and multi-iteration comparative scorecard generator.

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
- [x] 05-01: End-to-End Factory Orchestrator, CLI and Recovery Engine.
- [x] 05-02: Demonstration Packages: HR Policy Assistant & Maritime Spares Assistant with full 19-artifact suites.
- [x] 05-03: Third Unseen-Domain Acceptance, Resilience Testing, and Full Regression Pass.

---

### Phase 6: Reliability Audit, Reviewer UI & Final Submission
**Goal**: Forensically audit evaluation integrity, build a professional Next.js + FastAPI enterprise dashboard, author 7 technical documentation files, and verify end-to-end recruitment submission.  
**Depends on**: Phase 5  
**Requirements**: STRETCH-01, STRETCH-02, STRETCH-03, STRETCH-04, DEMO-01, DEMO-02, DEMO-03, REP-01, REP-02, REP-03  
**Success Criteria** (what must be TRUE):
  1. Priority 1 Evaluation Integrity Audit mathematically reconciles all 75 dev and 24 held-out cases; itemizes failure causes with zero score fabrication.
  2. Minimal, non-mocked FastAPI REST API (`forge/api/`) connects factory, reporting, and runner engines to clean endpoints.
  3. Professional Next.js App Router enterprise dashboard (`web/`) with restrained maritime styling connects to FastAPI for live runs, groundability, scorecards, and live chat.
  4. Complete technical documentation suite (7 markdown files) and `scripts/check_environment.py` verify clean reproducibility.
  5. Automated OceanAI review simulation script (`scripts/verify_submission.py`) validates all 11 evaluation criteria on an unseen 4th domain.  
**Plans**: 4 plans
- [x] 06-01: Priority 1 Evaluation Integrity Audit, mathematical reconciliation, and SHA-256 verification.
- [x] 06-02: Minimal, secure FastAPI backend API (`forge/api/`) and integration test suite.
- [x] 06-03: Next.js App Router enterprise reviewer dashboard (`web/`) with Tailwind CSS and Lucide icons.
- [x] 06-04: Comprehensive technical documentation (7 docs), submission verification script, and final regression pass.

---

## Milestone v1.1: Production-Ready Agent Factory & Conversational Workspace

**Defined:** 2026-11-25  
**Objective:** Upgrade ForgeAI from a v1.0 demonstration build into a cloud-deployable, genuinely model-assisted agent factory powered by NVIDIA Nemotron (retaining local Ollama for dev), paired with a ChatGPT-style conversational agent-creation workspace and strict zero-fabrication evaluation.

### v1.1 Phases Summary

- [x] **Phase 7 (v1.1 Phase 1): Baseline Stabilization** — Verify & commit `SameFileError`/upload-security fixes, fix `.md`/extension parser mismatch, separate offline vs live tests, and lock demo immutability.
- [x] **Phase 8 (v1.1 Phase 2): NVIDIA Nemotron Reliability** — Validate `NVIDIA_API_KEY` & supported catalog model ID, handle `reasoning_content` token budgets, verify structured JSON, add bounded retries/rate-limit handling, and enforce strict provider resolution.
- [x] **Phase 9 (v1.1 Phase 3): Real Model-Assisted Factory** — Wire selected `model_provider`/`model_name` from UI -> FastAPI -> `AgentFactoryOrchestrator`, convert Intake/Groundability LLM calls to async `.complete()`, fix `format_untrusted_document` bug, wire `AgentRunner` + `SemanticJudge`, and enforce explicit execution-mode telemetry.
- [x] **Phase 10 (v1.1 Phase 4): Evaluation Integrity & End-to-End Acceptance** — Isolate offline vs live suites, validate eval question quality & partition isolation, execute a genuine Nemotron College Placement Assistant run end-to-end, and verify standalone export.
- [x] **Phase 11 (v1.1 Phase 5): ChatGPT-Style Conversational UI** — Build a conversational workspace (sidebar history, new-agent flow, attachments, model selector, `<=5` question clarification dialogue, live factory telemetry, agent chat/citations/evals, advanced reviewer views) in responsive maritime styling with zero mocks.
- [~] **Phase 12 (v1.1 Phase 6): Deployment & Final Release** — Implemented SQLite restart-safe persistence, private-run auth/rate-limits/CORS, hardened Docker/Render packaging, and release documentation; offline suite (`246` passed), browser E2E (`13` passed), hosted Nemotron smoke, standalone Next.js build, and Uvicorn restart persistence verified (Docker Compose runtime & remote cloud E2E deferred pending Docker/cloud host).

---

### Phase 7 (v1.1 Phase 1): Baseline Stabilization
**Goal:** Establish a clean, verified Git baseline with upload/ingestion parity and separated test tiers before modifying LLM architecture.  
**Depends on:** Milestone v1.0 (`e0287ec`, `3496cf9`)  
**Requirements:** `BASE-01`, `BASE-02`, `BASE-03`, `BASE-04`, `BASE-05`  
**Atomic Execution Plans:**
- [x] `07-01`: Preserve verified `SameFileError`/upload-security fixes, unify `SUPPORTED_CORPUS_EXTENSIONS` parity across FastAPI & `DocumentIngestionPipeline`, add passive structured-text parsers (`.md`, `.json`, `.log`, `.yaml`, `.yml`), and add zero-chunk guard (`56e4a0a`).
- [x] `07-02`: Register `live_llm` and `browser_e2e` pytest markers in `pyproject.toml`, tag live Ollama & Playwright tests, and isolate offline API/frontend contract tests with mocked `BaseLLMClient` (`9b8789b`).
- [x] `07-03`: Clean temporary scratch probes, add `artifacts/runs/` to `.gitignore`, pass full sequential acceptance gates (`213` offline + `4` live_llm + `7` browser_e2e + live browser new-run E2E + `tsc`/`lint`/`build` + secret scan + demo integrity), and finalize Phase 7 summaries/verification.
**Negative & Security Tests:** Path traversal filenames (`../`, drive letters, null bytes), duplicate case-insensitive uploads, symlink escapes, differing-content destination protection, unsupported file upload rejection, zero skipped `.md` silent failures.  
**Verification Gate (Blocking):**
- Code: `git status` clean after checkpoint commits; zero changes in `artifacts/demonstrations/`.
- Runtime: `pytest -m offline` passes 100% cleanly under 30s; `test_new_run_ingestion_safety.py` passes 10/10.
- Product: Uploading `.md` and `.txt` files succeeds cleanly with all files parsed into `ingestion_manifest.json`.

---

### Phase 8 (v1.1 Phase 2): NVIDIA Nemotron Reliability
**Goal:** Make `NVIDIANemotronClient` production-hardened against real NVIDIA endpoints (`integrate.api.nvidia.com/v1`) and implement strict provider resolution.  
**Depends on:** Phase 7  
**Requirements:** `LLM-01`, `LLM-02`, `LLM-03`, `LLM-04`, `LLM-05`, `LLM-06`  
**Atomic Execution Plans:**
- [x] `08-01`: Validate `NVIDIA_API_KEY` securely, query authenticated `/v1/models`, update default `nvidia_model` in `config.py` / `.env.example` to `nvidia/nemotron-3.5-lightning-30b-a3b`, disable thinking for structured JSON calls, and reject empty/truncated responses (`dceda7c`).
- [x] `08-02`: Add bounded exponential backoff retries on `429`/transient `5xx`/timeouts, honor `Retry-After`, implement strict `resolve_llm_client(provider, model_name, strict=True)`, and honor `settings.llm_provider` (`2f8bc40`).
- [x] `08-03`: Record genuine inference telemetry on `BaseLLMClient`, verify live Nemotron text/structured JSON + Ollama compatibility + offline regression + secret scan, and finalize Phase 8 verification.
**Negative & Security Tests:** Missing/invalid `NVIDIA_API_KEY` raises `ProviderConnectionError` (no secret leakage in logs/exceptions); HTTP `429` triggers bounded retries then `ProviderRateLimitError`; `reasoning_content`-only truncated responses raise `ProviderSchemaError` rather than empty success; timeout raises `ProviderTimeoutError`.  
**Verification Gate (Blocking):**
- Code: Unit tests in `test_llm_providers.py` pass for mocked 401/429/timeout/reasoning payloads and strict resolver.
- Runtime: Live `NVIDIANemotronClient` health check, text completion, and Pydantic structured output succeed against `integrate.api.nvidia.com/v1` (measuring real latency).
- Product: Secrets remain strictly server-side (`scripts/scan_secrets.py` passes with 0 findings).

---

### Phase 9 (v1.1 Phase 3): Real Model-Assisted Factory
**Goal:** Eliminate silent `llm_client=None` execution across the API factory lifecycle and fix all broken/blocking LLM call paths.  
**Depends on:** Phase 8  
**Requirements:** `FACT-01`, `FACT-02`, `FACT-03`, `FACT-04`, `FACT-05`, `FACT-06`  
**Atomic Execution Plans:**
- [x] `09-01`: Update Next.js `RunLauncher` to default to NVIDIA Nemotron, wire `resolve_llm_client(..., strict=True)` in `start_run()`/`resume_run()`, and return HTTP 503/400 on unavailable providers (`6bc4dbd`).
- [x] `09-02`: Fix `GroundabilityGuard._assess_with_llm*` (`metadata={"source": ...}`), migrate `IntakeInterviewer` & `GroundabilityGuard` to native async `await complete()`, inject `llm_client` across stages, and enforce strict mid-run error propagation (`f217ad9`).
- [x] `09-03`: Record per-stage & resume-safe LLM telemetry, `execution_mode`, and `fallback_used` in manifests/reports, forbid `ready_for_deployment` on deterministic/fallback runs, and verify offline/live Nemotron/browser/demo/secret gates.
**Negative & Security Tests:** Hosted provider selected with missing key fails fast (HTTP 400/503, never runs deterministic fallback); mid-run provider outage marks evaluation `UNVERIFIED` or fails stage explicitly; deterministic `llm_client=None` test runs never emit `ready_for_deployment`; `<untrusted_document>` prompt injection tests remain enforced.  
**Verification Gate (Blocking):**
- Code: Zero synchronous `.generate()` calls from async orchestrator stages; `GroundabilityGuard` LLM tests pass without `TypeError`.
- Runtime: Factory run telemetry confirms `llm_calls_count > 0` across Intake, Groundability, Runner, and SemanticJudge when hosted provider is configured.
- Product: `quality_report.json` / `.md` accurately disclose model provider vs deterministic execution mode.

---

### Phase 10 (v1.1 Phase 4): Evaluation Integrity & End-to-End Acceptance
**Goal:** Prove full end-to-end model-assisted agent synthesis, optimization, and held-out validation using the College Placement Assistant corpus.  
**Depends on:** Phase 9  
**Requirements:** `EVALV11-01`, `EVALV11-02`, `EVALV11-03`, `EVALV11-04`, `EVALV11-05`  
**Atomic Execution Plans:**
- `10-01`: Verify `EvaluationGenerator` case naturalness, non-duplication, evidence support, and strict dev vs held-out partition isolation on hosted runs.
- `10-02`: Execute an end-to-end NVIDIA Nemotron-powered College Placement Assistant run (`internship_rules.txt`, `offer_guidelines.txt`, `placement_policy.txt`), inspect real `optimization_history.json`, `quality_report.md`, refusal boundaries, grounded citations, and verify standalone `runnable_agent/` execution.
**Negative & Security Tests:** Out-of-scope salary guarantee & company eligibility probes trigger explicit refusal; unverified citations fail `DeterministicJudge` veto; corrupted/empty docs skip safely; historical `demo_a`, `demo_b`, `demo_c` checksums remain 100% untouched.  
**Verification Gate (Blocking):**
- Code: `test_audit_verification.py` and `test_demonstrations.py` pass 100%.
- Runtime: Separated offline vs live test suites both pass cleanly without timeouts or skipped security checks.
- Product: Live College Placement Assistant produces concise, cited, model-generated answers and honest evaluation scores matching executed traces.

---

### Phase 11 (v1.1 Phase 5): ChatGPT-Style Conversational UI
**Goal:** Transform the Next.js reviewer dashboard into an intuitive ChatGPT-style conversational agent-building workspace while preserving deep reviewer inspection views.  
**Depends on:** Phase 10  
**Requirements:** `UI-01`, `UI-02`, `UI-03`, `UI-04`, `UI-05`  
**Atomic Execution Plans:**
- `11-01`: Design and implement backend API support for staged interactive clarification (`POST /api/runs/clarify` + `draft_id`/`clarification_answers` in `POST /api/runs`), Knowledge Base & Optimization artifact endpoints (`/knowledge`, `/optimization`), and honest execution-mode/provider telemetry on summary/status models.
- `11-02`: Configure `Orchestrator Dark` design tokens (`projects/5250438811249668813`) and build the shared Next.js 15 workspace shell (persistent sidebar, top selected-agent header, URL-synchronized `?view=&run=` navigation, `440px` right `ContextualInspector` drawer).
- `11-03`: Implement conversational creation Screens `01`–`04` (`New Agent Home`, `Conversational Clarification`, `Requirements Review`, `Factory Build Progress`) with validated attachments, draft persistence, and Nemotron/Ollama selection.
- `11-04`: Complete workspace & inspector Screens `05`–`15` (`My Agents`, `Knowledge Base`, `Evaluations`, `Agent Playground`, `Quality Reports`, `Advanced Reviewer Blueprint & Optimization`) plus responsive `390px`/`768px`/`1024px`/`1440px` and full recruiter E2E verification.
**Negative & Security Tests:** Invalid file uploads, duplicate filenames, missing brief, and backend error/timeout states render explicit user-facing alerts; zero React 19 object-child exceptions or Next.js dev overlay errors; zero mocked progress timers or fabricated data.  
**Verification Gate (Blocking):**
- Code: `npx tsc --noEmit`, `npm run lint`, `npm run build` pass with 0 errors/warnings.
- Runtime: Playwright E2E verifies sidebar switching, attachments, `<= 5` clarification flow, live telemetry, citations, refusal UI, and advanced views with 0 console/page errors.
- Product: Responsive maritime dark-navy UX works end-to-end against real FastAPI + NVIDIA Nemotron.

---

### Phase 12 (v1.1 Phase 6): Deployment & Final Release
**Goal:** Harden persistence, security, and cloud configuration, deploy Next.js + FastAPI, and verify real cloud end-to-end execution.  
**Depends on:** Phase 11  
**Requirements:** `DEPLOY-01`, `DEPLOY-02`, `DEPLOY-03`, `DEPLOY-04`  
**Atomic Execution Plans:**
- `12-01`: Replace fragile in-memory-only `active_runs` / `_runner_cache` dependencies with durable SQLite registry (`forge/api/persistence.py`, `DATABASE_URL`), startup interrupted-run reconciliation (without trusting stale PIDs alone), `POST /api/runs/{id}/cancel` race guards, and persistent chat transcripts (`GET`/`POST /api/runs/{id}/chat`).
- `12-02`: Implement hybrid auth (`FORGE_API_TOKEN` protecting private runs/chats/mutations while keeping public `demo_*` readable), sliding-window rate limiting, `MAX_CONCURRENT_RUNS`, batch upload caps, env-driven CORS, security headers, and expanded secret scrubbing.
- `12-03`: Package non-root Dockerfiles (FastAPI + Next.js standalone with parameterized `BACKEND_INTERNAL_URL`), `docker-compose.yml` durable volumes, `render.yaml`, `.env.example`, and Compose/volume verification.
- `12-04`: Update `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `LIMITATIONS.md` (with CGPA GroundabilityGuard root cause), and `REVIEWER_GUIDE.md`; run full offline, browser E2E, restart-recovery, bounded live Nemotron, demo integrity, and secret-scan gates.
**Negative & Security Tests:** Server restart mid-run or post-run preserves status and chat availability; unauthorized CORS origins blocked; oversized/malicious uploads and rate-limit bursts rejected cleanly; `NVIDIA_API_KEY` never appears in frontend bundle or API payloads.  
**Verification Gate (Blocking):**
- Code: `scripts/scan_secrets.py` = 0 findings; production builds clean.
- Runtime: Live cloud deployment passes health, upload, clarification, hosted Nemotron synthesis, evaluation, and chat E2E checks.
- Product: Complete reviewer guide with actual measured cloud latency, token usage/cost, and candid limitations.

---
*Roadmap updated: 2026-11-25 for ForgeAI v1.1 (preserving v1.0 Phases 0–6 history)*
