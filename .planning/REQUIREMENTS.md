# Requirements: ForgeAI

**Defined:** 2026-11-24  
**Project:** ForgeAI — The Agent That Builds Agents  
**Core Value:** Autonomous, evidence-grounded agent generation from unseen briefs and documents with zero hardcoded domain assumptions, verified by an independent adversarial judge and self-correcting optimizer loop.

---

## v1 Requirements

### 1. Document Ingestion & Intake Interviewer (INTAKE)
- [x] **INTAKE-01**: Ingest document folders containing PDF, CSV, TXT, and DOCX files, extracting clean text and preserving file metadata. *(Phase 1, Plan 01-01)*
- [x] **INTAKE-02**: Read a 1-paragraph business brief and inspect document folder to formulate at most 5 targeted clarifying questions. *(Phase 1, Plan 01-02)*
- [x] **INTAKE-03**: Support interactive CLI/API dialogue for answering clarification questions. *(Phase 1, Plan 01-02)*
- [x] **INTAKE-04**: Synthesize brief, document context, and dialogue into a structured requirements document: `scope`, `audience`, `tone`, `must-answer topics`, `must-refuse topics`. *(Phase 1, Plan 01-02)*

### 2. Groundability Guard (GUARD)
- [x] **GUARD-01**: Analyze structured requirements against indexed document corpus to detect unsupported or unverifiable claims. *(Phase 1, Plan 01-03)*
- [x] **GUARD-02**: Explicitly flag and reject unsupported requirements at the intake stage, preventing hallucinated scope. *(Phase 1, Plan 01-03)*
- [x] **GUARD-03**: Support human checkpoint approval to review, confirm, or amend flagged groundability gaps before proceeding to generation. *(Phase 1, Plan 01-03)*

### 3. Declarative Agent Generator (GEN)
- [x] **GEN-01**: Generate a complete, declarative agent specification in versioned YAML/JSON format from verified requirements. *(Phase 2, Plan 02-02)*
- [x] **GEN-02**: Synthesize high-fidelity system prompts enforcing domain constraints, citation rules, and refusal boundaries. *(Phase 2, Plan 02-02)*
- [x] **GEN-03**: Configure tailored chunking, embedding, top-k retrieval, and similarity threshold parameters based on document characteristics. *(Phase 2, Plan 02-02)*
- [x] **GEN-04**: Define an explicit output contract specifying response structure, citation format, and refusal schema. *(Phase 2, Plan 02-02)*

### 4. Safe Tool Registry & Attachment Guard (TOOL)
- [x] **TOOL-01**: Maintain a sandboxed tool registry containing: `csv_lookup` (tabular search), `calculator` (safe math evaluation), `public_weather_api` (keyless HTTP e.g. Open-Meteo), and `current_datetime` (temporal anchor). *(Phase 2, Plan 02-01)*
- [x] **TOOL-02**: Validate all tool inputs against Pydantic JSON schemas with strict argument size and timeout limits. *(Phase 2, Plan 02-01)*
- [x] **TOOL-03**: Enforce strict tool selection policy: the factory must attach ONLY the tools justified by the requirements (e.g. attaching weather tool to HR assistant is a defect). *(Phase 2, Plan 02-01)*
- [x] **TOOL-04**: Provide path traversal protection and ReDoS regex safety on all filesystem and search tool executions. *(Phase 2, Plan 02-01)*

### 5. Grounded Evaluation Generator (EVAL)
- [x] **EVAL-01**: Automatically generate at least 20 evidence-backed test cases directly from the ingested documents. *(Phase 3, Plan 03-01)*
- [x] **EVAL-02**: Balance test distribution across 7 distinct case types: single-doc factual, multi-fact, cross-document, ambiguous, unsupported, out-of-scope refusal, and tool-use. *(Phase 3, Plan 03-01)*
- [x] **EVAL-03**: Persist and version all generation prompts used by the eval generator. *(Phase 3, Plan 03-01)*
- [x] **EVAL-04**: Store evaluation datasets with immutable IDs, ground-truth fact assertions, and source document chunk references. *(Phase 3, Plan 03-01)*

### 6. Independent Multi-Criteria Judge (JUDGE)
- [x] **JUDGE-01**: Execute automated per-case evaluation assessing: factual correctness, source grounding, adherence to refusal boundaries, and tool selection validity. *(Phase 3, Plan 03-02)*
- [x] **JUDGE-02**: Defend against LLM-as-a-judge failure modes: position bias, self-preference, and verbosity bias. *(Phase 3, Plan 03-02)*
- [x] **JUDGE-03**: Integrate deterministic verification checks (regex pattern matching, fact containment, citation chunk ID verification) alongside model scoring. *(Phase 3, Plan 03-02)*
- [x] **JUDGE-04**: Output structured judge verdicts with confidence scores, cited evidence, and failure explanations. *(Phase 3, Plan 03-02)*
- [x] **JUDGE-05**: Guarantee reproducible scoring across identical test runs with deterministic seed/temperature configurations. *(Phase 3, Plan 03-02)*

### 7. Closed-Loop Critic–Optimizer (OPT)
- [x] **OPT-01**: Ingest judge evaluation results and classify every failure into an explicit failure taxonomy: `retrieval miss`, `prompt defect`, `hallucination`, `wrong refusal`. *(Phase 4, Plan 04-01)*
- [x] **OPT-02**: Formulate and apply targeted surgical patches to agent system prompts or retrieval parameters without regenerating the entire agent from scratch. *(Phase 4, Plan 04-02)*
- [x] **OPT-03**: Enforce a strict maximum of 3 optimization iterations per generation run. *(Phase 4, Plan 04-02)*
- [x] **OPT-04**: Maintain a detailed mutation audit log recording: what changed, why, which failure category was addressed, and score delta before/after. *(Phase 4, Plan 04-02)*

### 8. Honest Reporting & Scorecards (REP)
- [x] **REP-01**: Generate a comprehensive Markdown and JSON final quality report detailing final performance metrics and known remaining gaps. *(Phase 4, Plan 04-03)*
- [x] **REP-02**: Export per-iteration comparative scorecards tracking metric evolution across all evaluation dimensions. *(Phase 4, Plan 04-03)*
- [x] **REP-03**: Provide candid failure explanations for unresolved cases, upholding the principle: "A factory that claims 100% is suspicious; a factory that explains its 78% is hired." *(Phase 4, Plan 04-03)*

### 9. Generic Agent Runner (RUN)
- [x] **RUN-01**: Provide a generic execution runtime engine capable of loading any produced declarative agent definition. *(Phase 2, Plan 02-03)*
- [x] **RUN-02**: Connect the agent runtime dynamically to the selected tools and indexed document retrieval store. *(Phase 2, Plan 02-03)*
- [x] **RUN-03**: Offer a responsive interactive CLI chat interface (and optional lightweight web UI) for end-user interaction. *(Phase 2, Plan 02-03)*

### 10. Demonstrations & Unseen Generalization (DEMO)
- [x] **DEMO-01**: Execute Run A end-to-end: HR Policy Assistant over HR policy PDFs, committing all generated artifacts (requirements, definition, eval set, iteration log, scorecard, final report). *(Phase 5, Plan 05-02)*
- [x] **DEMO-02**: Execute Run B end-to-end: Maritime Spare-Parts Procurement Assistant over catalogue CSV + supplier PDFs, committing all generated artifacts. *(Phase 5, Plan 05-02)*
- [x] **DEMO-03**: Verify unattended headless execution against a mock unseen brief and document set, ensuring zero human intervention required at review time. *(Phase 5, Plan 05-03)*

---

## v2 Requirements (Deferred / Stretch Goals)

- **STRETCH-01**: Prompt Tournament — Generator proposes 2-3 candidate system prompts; eval set runs across candidates and selects winner.
- **STRETCH-02**: Budget Enforcement — Track token and latency budget per run with early stopping when iterations stop yielding improvements.
- **STRETCH-03**: Factory vs. Human Baseline — Hand-write baseline agent and run evaluations demonstrating factory superiority or tradeoffs.
- **STRETCH-04**: Regression Mode — Automatically re-evaluate existing test suite when documents are updated to detect knowledge breakages.

---

## Out of Scope

| Feature | Reason |
|:---|:---|
| Multi-tenant user auth & billing SaaS | Superfluous for assignment scope; distracts from core agent engineering reliability. |
| External hosted vector SaaS (Pinecone, Weaviate) | Hinders local reproducibility and reviewer execution. SQLite + FAISS/BM25 provides zero-friction evaluation. |
| Hardcoded domain templates | Violates fundamental requirement: factory must generalize unattended to unseen domains. |

---

## Requirements Traceability Matrix

| Requirement ID | Requirement Summary | Assigned Phase | Verification Gate | Status |
|:---|:---|:---:|:---|:---:|
| **INTAKE-01** | Multi-format document ingestion (PDF, CSV, TXT) | Phase 1 | Unit tests parse sample docs with clean chunk extraction | Complete |
| **INTAKE-02** | Brief analysis & $\le 5$ clarifying questions | Phase 1 | Test confirms $\le 5$ relevant questions generated | Complete |
| **INTAKE-03** | Interactive CLI/API dialogue | Phase 1 | Mock dialogue session records valid responses | Complete |
| **INTAKE-04** | Structured requirements contract synthesis | Phase 1 | Schema validation confirms all required fields present | Complete |
| **GUARD-01** | Cross-reference requirements against document facts | Phase 1 | Test detects ungrounded requirements | Complete |
| **GUARD-02** | Reject & flag unsupported requirements | Phase 1 | Negative test rejects ungrounded requirement prompt | Complete |
| **GUARD-03** | Human checkpoint for requirements approval | Phase 1 | CLI confirmation flow accepts/edits contract | Complete |
| **GEN-01** | Declarative agent definition YAML/JSON synthesis | Phase 2 | Schema validator validates complete agent definition | Complete |
| **GEN-02** | System prompt synthesis with guardrails | Phase 2 | System prompt contains required constraints & refusal rules | Complete |
| **GEN-03** | Retrieval parameter tuning configuration | Phase 2 | Generated config specifies chunk size, top_k, threshold | Complete |
| **GEN-04** | Output contract specification | Phase 2 | Agent output matches defined JSON/citation contract | Complete |
| **TOOL-01** | Safe tool registry implementation | Phase 2 | Tool tests execute CSV, calculator, weather, date tools | Complete |
| **TOOL-02** | Tool argument schema validation & timeouts | Phase 2 | Tests verify 5MB payload limit, invalid schema reject, timeout | Complete |
| **TOOL-03** | Strict tool selection policy enforcement | Phase 2 | Negative test fails if HR agent attaches weather tool | Complete |
| **TOOL-04** | Path traversal & ReDoS security guards | Phase 2 | Security tests reject path traversal and ReDoS patterns | Complete |
| **EVAL-01** | Auto-generation of $\ge 20$ grounded test cases | Phase 3 | Generator produces $\ge 20$ valid test cases | Complete |
| **EVAL-02** | Balanced distribution across 3 test case types | Phase 3 | Test suite verifies answerable, refusal, edge cases present | Complete |
| **EVAL-03** | Generation prompt versioning and logging | Phase 3 | Prompts committed and reproducible | Complete |
| **EVAL-04** | Test case persistence with ground truth citations | Phase 3 | JSON test cases contain source citations and expected facts | Complete |
| **JUDGE-01** | Multi-criteria automated scoring | Phase 3 | Judge evaluates correctness, grounding, refusals, tools | Complete |
| **JUDGE-02** | LLM judge debiasing mechanisms | Phase 3 | Position swap and length normalization tests pass | Complete |
| **JUDGE-03** | Deterministic factual and citation assertions | Phase 3 | Deterministic rule engine catches hallucinated fact strings | Complete |
| **JUDGE-04** | Structured judge output with explanations | Phase 3 | Judge verdict parses strictly to Pydantic schema | Complete |
| **JUDGE-05** | Reproducible scoring validation | Phase 3 | Identical input evaluation produces consistent score | Complete |
| **OPT-01** | Failure taxonomy classification | Phase 4 | Classifier assigns exact failure category to eval misses | Pending |
| **OPT-02** | Targeted surgical prompt/retrieval patching | Phase 4 | Patch modifies only targeted config without full regen | Pending |
| **OPT-03** | Max 3 optimization iterations limit | Phase 4 | Loop terminates $\le 3$ iterations even if evals fail | Pending |
| **OPT-04** | Immutable mutation log with score deltas | Phase 4 | JSON log captures diffs, reasons, and before/after metrics | Complete |
| **REP-01** | Honest quality report generation | Phase 4 | Report renders Markdown/JSON detailing metrics and gaps | Complete |
| **REP-02** | Per-iteration comparative scorecard | Phase 4 | Scorecard displays progression across iterations 0 to N | Complete |
| **REP-03** | Unresolved failure explanation | Phase 4 | Report explicitly articulates root cause of remaining failures | Complete |
| **RUN-01** | Generic agent runtime engine | Phase 2 | Generic runner loads and runs arbitrary agent definition | Complete |
| **RUN-02** | Runtime dynamic tool and retrieval wiring | Phase 2 | Agent queries assigned retrieval index and calls tools | Complete |
| **RUN-03** | Interactive CLI chat interface | Phase 2 | CLI chat loop allows interactive query and response | Complete |
| **DEMO-01** | Demo Run A: HR Policy Assistant artifacts | Phase 5 | Full artifact suite committed for Run A | Complete |
| **DEMO-02** | Demo Run B: Ship Spares Assistant artifacts | Phase 5 | Full artifact suite committed for Run B | Complete |
| **DEMO-03** | Unattended execution on unseen brief | Phase 5 | Headless runner finishes unseen brief end-to-end | Complete |

**Coverage:**
- Mandatory v1 requirements: 36 total
- Mapped to roadmap phases: 36 (100% mapped)
- Unmapped: 0

---

## v1.1 Requirements (Milestone: Production-Ready Agent Factory & Conversational Workspace)

**Defined:** 2026-11-25  
**Evidence Baseline:** `.planning/codebase/` (7 mapped docs)

### Phase 7 (v1.1 Phase 1): Baseline Stabilization (`BASE`)
- [x] **BASE-01**: Verify and commit existing `SameFileError`, duplicate filename, traversal, symlink, concurrency, and resume fixes cleanly to local Git. *(Phase 7, Plan 07-01, commit `56e4a0a`)*
- [x] **BASE-02**: Resolve upload extension vs ingestion parser mismatch (`.md`, `.json`, `.log`, `.yaml`, `.yml` in `ALLOWED_EXTENSIONS` vs `{.pdf, .docx, .csv, .txt}` in `DocumentIngestionPipeline`) so accepted uploads parse cleanly or disallowed formats fail explicitly at upload. *(Phase 7, Plan 07-01, commit `56e4a0a`)*
- [x] **BASE-03**: Preserve `demo_a_hr_policy`, `demo_b_maritime_spares`, and `demo_c_healthcare_clinic` SHA-256 manifests and evaluation scores untouched. *(Phase 7, Plan 07-03)*
- [x] **BASE-04**: Separate fast offline/unit test markers from slow live-inference and browser tests in pytest configuration (`pyproject.toml` / tests). *(Phase 7, Plan 07-02, commit `9b8789b`)*
- [x] **BASE-05**: Clean temporary probe files (`verify_nemotron.py`, `debug_nemotron_raw.py`) or formalize into proper tests/scripts and establish a clean Git baseline. *(Phase 7, Plan 07-03)*

### Phase 8 (v1.1 Phase 2): NVIDIA Nemotron Reliability (`LLM`)
- [x] **LLM-01**: Securely validate `NVIDIA_API_KEY` server-side via `Settings`/`.env` without logging or exposing secrets. *(Phase 8, Plans 08-01 & 08-03)*
- [x] **LLM-02**: Verify and update configured NVIDIA model ID against the authenticated `https://integrate.api.nvidia.com/v1/models` catalog (replacing deprecated `nvidia/llama-3.1-nemotron-70b-instruct`). *(Phase 8, Plan 08-01, commit `dceda7c`)*
- [x] **LLM-03**: Handle NVIDIA reasoning models (`reasoning_content` vs `content`) with sufficient token budgets so `complete()` never returns silent empty strings. *(Phase 8, Plan 08-01, commit `dceda7c`)*
- [x] **LLM-04**: Verify `complete_structured()` JSON schema adherence and Pydantic validation on live NVIDIA Nemotron responses. *(Phase 8, Plans 08-01 & 08-03)*
- [x] **LLM-05**: Implement bounded exponential-backoff retries and rate-limit (`429`) / `5xx` / timeout error handling with explicit typed exceptions. *(Phase 8, Plan 08-02, commit `2f8bc40`)*
- [x] **LLM-06**: Implement strict provider/model resolution (`resolve_llm_client(provider, model_name, strict=True)`) preserving local Ollama for dev and avoiding unmotivated Gemini additions unless a concrete gap requires it. *(Phase 8, Plan 08-02, commit `2f8bc40`)*

### Phase 9 (v1.1 Phase 3): Real Model-Assisted Factory (`FACT`)
- [x] **FACT-01**: Propagate selected `model_provider` and `model_name` from Next.js through `POST /api/runs` and `POST /api/runs/{id}/resume` into `RunExecutionManager` and `AgentFactoryOrchestrator`. *(Phase 9, Plan 09-01, commit `6bc4dbd`)*
- [x] **FACT-02**: Replace blocking `.generate()` calls in `IntakeInterviewer` and `GroundabilityGuard` with native `async`/`await` `.complete()` calls; preserve deterministic security/rule guards independently. *(Phase 9, Plan 09-02, commit `f217ad9`)*
- [x] **FACT-03**: Fix `format_untrusted_document(..., source=...)` `TypeError` in `GroundabilityGuard._assess_with_llm()` (`metadata={"source": ...}`) and pass `self.llm_client` into `GroundabilityGuard` from `AgentFactoryOrchestrator`. *(Phase 9, Plan 09-02, commit `f217ad9`)*
- [x] **FACT-04**: Connect real resolved `llm_client` into `AgentRunner` and `SemanticJudge` during optimization (Stage 6–7) and held-out validation (Stage 8). *(Phase 9, Plans 09-01 & 09-02)*
- [x] **FACT-05**: Never silently substitute deterministic extraction for requested hosted inference; fail explicitly on unavailable/errored hosted providers. *(Phase 9, Plans 09-01 & 09-02)*
- [x] **FACT-06**: Record actual `execution_mode`, provider/model metadata, LLM call counts, inference latency, and fallback flags in `manifest.json` and `quality_report.json`; forbid `ready_for_deployment` verdicts for deterministic-only (`llm_client=None`) runs. *(Phase 9, Plan 09-03)*

### Phase 10 (v1.1 Phase 4): Evaluation Integrity & End-to-End Acceptance (`EVALV11`)
- [x] **EVALV11-01**: Keep offline unit test suites strictly isolated from live NVIDIA/Ollama suites with explicit pytest markers.
- [x] **EVALV11-02**: Verify naturalness, grounding, and non-duplication of generated evaluation questions across domains while keeping dev/held-out splits frozen post-generation.
- [x] **EVALV11-03**: Execute a full genuinely model-assisted College Placement Assistant run using its 3 synthetic TXT documents and NVIDIA Nemotron.
- [x] **EVALV11-04**: Verify persisted telemetry proves real LLM calls, measured latencies, truthful pass rates, accurate refusal behavior, verified citations, and runnable standalone `runnable_agent/` execution.
- [x] **EVALV11-05**: Preserve all historical HR, Maritime, and Healthcare demonstration artifacts untouched.

### Phase 11 (v1.1 Phase 5): ChatGPT-Style Conversational UI (`UI`)
- [x] **UI-01**: Preserve existing Next.js 15 App Router + FastAPI architecture with zero mocked backend data or fabricated progress.
- [x] **UI-02**: Build a ChatGPT-style conversational workspace featuring persistent sidebar agent/run history and a streamlined new-agent creation flow.
- [x] **UI-03**: Support corpus file attachments, upload error feedback, and explicit hosted/local model selection in the conversational composer.
- [x] **UI-04**: Implement guided interactive clarification dialogue (`<= 5` questions from `IntakeInterviewer`) wired to real backend API endpoints before agent synthesis.
- [x] **UI-05**: Display live factory stage telemetry, real errors, interactive agent chat with verified citations, evaluation breakdown, and optimization diff history while keeping advanced reviewer inspector tabs accessible in responsive maritime styling.

### Phase 12 (v1.1 Phase 6): Deployment & Final Release (`DEPLOY`)
- [x] **DEPLOY-01**: Design and implement persistent run state, artifact storage, and checkpoint recovery across server restarts (eliminating fragile in-memory-only active run/runner assumptions). *(Verified via SQLite test suite and real Uvicorn process restart; Docker named-volume runtime pending Docker host.)*
- [x] **DEPLOY-02**: Configure production FastAPI and Next.js deployments with locked CORS origins, upload size/format validation, rate-limit protection, and server-side-only `NVIDIA_API_KEY` handling.
- [ ] **DEPLOY-03**: Execute live cloud end-to-end acceptance tests (new agent creation, clarification dialogue, hosted Nemotron factory run, chat citations, refusal check). *(Local UI + hosted NVIDIA Nemotron factory smoke and Phase 11 E2E verified; deployed remote cloud URL acceptance deferred pending cloud deployment.)*
- [x] **DEPLOY-04**: Document actual measured latency, token/API costs, known limitations, and reproducible reviewer startup/verification commands in final release documentation.

### v1.1 Traceability Matrix

| Requirement Range | Assigned Phase | Blocking Acceptance Gate | Status |
| :--- | :--- | :--- | :---: |
| **BASE-01..05** | Phase 7 (v1.1 Phase 1) | Clean Git tree, parser parity, ingestion safety + 213 offline + 4 live_llm + 7 browser_e2e green, demos untouched | Complete |
| **LLM-01..06** | Phase 8 (v1.1 Phase 2) | Live Nemotron catalog match, non-empty reasoning+JSON completion, bounded retries, strict resolver & telemetry tests green | Complete |
| **FACT-01..06** | Phase 9 (v1.1 Phase 3) | Zero `llm_client=None` silent fallback on hosted runs, async intake/guard fixed, execution mode enforced in reports | Complete |
| **EVALV11-01..05** | Phase 10 (v1.1 Phase 4) | Genuine Nemotron-executed College Placement run verified end-to-end with real telemetry & standalone bundle | Complete |
| **UI-01..05** | Phase 11 (v1.1 Phase 5) | Playwright E2E green across sidebar, <=5-question clarification, live telemetry, chat citations, `tsc` + `lint` + `build` | Complete |
| **DEPLOY-01..04** | Phase 12 (v1.1 Phase 6) | `DEPLOY-01/02/04` verified; `DEPLOY-03` hosted-Nemotron local E2E passed, remote cloud/Docker runtime deferred | Partial |

---
*Requirements updated: 2026-11-25 for Milestone v1.1*
