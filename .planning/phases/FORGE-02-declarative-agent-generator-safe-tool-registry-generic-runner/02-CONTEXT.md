# Phase 2: Declarative Agent Generator, Safe Tool Registry & Generic Runner — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 2 builds the core generative agent factory and runtime execution engine for ForgeAI.
It encompasses:
1. Safe Tool Registry (`forge/tools/registry/`) implementing four production tools:
   - `csv_lookup`: Safe tabular search with column filtering, path traversal protection, and ReDoS safety.
   - `calculator`: Deterministic AST-based arithmetic evaluation with zero `eval()` / `exec()`.
   - `current_datetime`: Temporal anchor providing ISO-8601 datetime and day-of-week context.
   - `public_weather_api`: Open-Meteo keyless HTTP client with strict hostname allowlisting and SSRF protection.
2. Strict Tool Attachment Guard (`forge/tools/attachment_guard.py`):
   - Programmatically verifies that each attached tool is justified by the approved brief and requirements.
   - Explicitly rejects unnecessary or unauthorized tool attachment (e.g. attaching weather tool to an HR policy assistant).
3. Declarative Agent Generator (`forge/generator/`):
   - Synthesizes a portable, versioned JSON `AgentDefinition` from Pydantic `StructuredRequirements` and `GroundabilityReport`.
   - Enforces the Anti-Hallucination Invariant: unsupported capabilities are never approved as agent behaviors; they are strictly compiled into `refusal_boundaries`.
   - Configures system prompts, retrieval parameters (chunk size, overlap, top-k), citation rules, tool permissions, and structured output contracts.
4. Lightweight Retrieval Enhancement:
   - Implements sub-10ms rule-based query expansion and negation polarity detection to overcome lexical BM25 synonym gaps without heavy external infrastructure.
5. Generic Agent Runner (`forge/runner/`):
   - A domain-agnostic execution engine that loads any valid `AgentDefinition`.
   - Executes retrieval, enforces refusal boundaries, dispatches approved tools via Phase 0's `MCPGateway`, captures complete execution traces, and maintains conversation history.
   - Includes interactive CLI interface.
6. Multi-Domain Verification & Local Ollama Integration:
   - Tests runner across two distinct domains (HR policy assistant and maritime procurement assistant) and previously unseen brief configurations using local `llama3.2:3b`.
</domain>

<decisions>
## Implementation Decisions

### 1. Safe Tool Registry Architecture
- **D-01: Sandboxed Calculator via Python AST:**
  - *Decision:* Evaluate mathematical expressions by parsing Python AST (`ast.parse(expr, mode='eval')`) allowing strictly `ast.Expression`, `ast.BinOp`, `ast.UnaryOp`, `ast.Constant`, and whitelisted math functions (`round`, `abs`, `min`, `max`, `sqrt`).
  - *Security Invariant:* Any expression containing names, calls to unapproved functions, attributes, imports, list comprehensions, or control flow raises `ValidationError`. Zero `eval()` or `exec()`.
- **D-02: CSV Lookup Tool with Traversal & ReDoS Guards:**
  - *Decision:* Inspects CSV files loaded during ingestion or explicitly permitted in the agent definition.
  - *Security Invariant:* Paths resolved via `resolve_safe_path(target_csv, allowed_root)`. Regex filters checked with `is_safe_regex`.
- **D-03: Temporal Anchor Tool:**
  - *Decision:* Exposes current system timestamp, date, time, and timezone offset to ground time-sensitive policy queries (e.g. probationary periods, fiscal years).
- **D-04: Keyless Weather API with Strict SSRF & Hostname Protection:**
  - *Decision:* Connects to Open-Meteo (`https://api.open-meteo.com/v1/forecast`).
  - *SSRF Defense Invariant:* Strict allowlist: ONLY `api.open-meteo.com` hostname permitted. Disallows numeric IPs, localhost, RFC 1918 private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), AWS metadata service (`169.254.169.254`), non-standard ports, and non-HTTPS protocols. Bounded 5.0s timeout.

### 2. Tool Selection & Attachment Policy
- **D-05: Strict Justification Rule (TOOL-03):**
  - *Decision:* The factory inspects `StructuredRequirements.must_answer_topics` and `scope`.
  - Tools are attached ONLY if explicitly justified:
    - Tabular catalogue search / inventory / part numbers $\to$ `csv_lookup`
    - Calculations, allowances, unit prices, totals $\to$ `calculator`
    - Temporal eligibility, dates, calendar queries $\to$ `current_datetime`
    - Weather, maritime sea conditions, port weather $\to$ `public_weather_api`
  - Attaching an unjustified tool (e.g., weather to HR policy) raises `ToolAttachmentViolationError` and fails generation.

### 3. Declarative Agent Definition Contract
- **D-06: Portable Pydantic Specification (`AgentDefinition`):**
  - Fields: `agent_id`, `name`, `version`, `identity`, `purpose`, `system_prompt`, `approved_scope`, `refusal_boundaries`, `audience`, `tone`, `retrieval_config`, `tools`, `output_contract`, `model_config`, `metadata`.
  - Stored and versioned as JSON under `artifacts/agents/{agent_id}/agent_definition.json`.
- **D-07: Anti-Hallucination Scope Invariant:**
  - `approved_scope` contains strictly capabilities classified as `SUPPORTED` in `GroundabilityReport`.
  - Any item classified as `UNSUPPORTED` or `PARTIALLY_SUPPORTED` is injected directly into `refusal_boundaries` and `system_prompt` as an explicit refusal directive.

### 4. Retrieval Improvement: Lightweight Query Expansion
- **D-08: Sub-10ms Domain Term Expansion:**
  - *Decision:* Prepend expanded synonym terms (e.g. "vacation" $\to$ "annual leave vacation time off") to BM25 query text.
  - Maintains zero-dependency offline architecture while bridging lexical gaps.
- **D-09: Negation Polarity Guard:**
  - *Decision:* Detect negation keywords (`no`, `not`, `never`, `excluded`, `ineligible`). If query asks about an excluded topic, prevent positive matching against affirmative text.

### 5. Generic Agent Runner Engine
- **D-10: Domain-Agnostic Execution Loop (`AgentRunner`):**
  - Runner contains zero domain-specific logic (no HR or Maritime hardcoding).
  - Workflow:
    1. Check input against `refusal_boundaries`: immediate refusal if query matches prohibited scope.
    2. Retrieve top-k chunks from `BM25Index` with query expansion.
    3. Tool evaluation: if query requires approved tool, execute via `MCPGateway` and log `ToolExecutionTrace`.
    4. Generate response with LLM client (`llama3.2:3b` default).
    5. Output contract validation: enforce structured response format with source citations.
    6. Citation verification: verify that all cited chunk IDs exist in the retrieved evidence.
    7. Record `AgentExecutionTrace` and update conversation history.

</decisions>

<specifics>
## Package & Module Scaffolding for Phase 2

```text
forge/
  ├── tools/
  │   ├── base.py                   # Reused from Phase 0 (BaseTool, ToolParameterSchema, ToolResult)
  │   ├── gateway.py                # Reused from Phase 0 (MCPGateway)
  │   ├── registry/
  │   │   ├── __init__.py
  │   │   ├── calculator.py         # AST-based arithmetic tool
  │   │   ├── csv_lookup.py         # Safe CSV search tool
  │   │   ├── current_date.py       # Temporal anchor tool
  │   │   └── weather.py            # Open-Meteo keyless HTTP client with SSRF guard
  │   └── attachment_guard.py       # Validates tool justification against requirements
  ├── generator/
  │   ├── __init__.py
  │   ├── models.py                 # AgentDefinition, RetrievalConfig, OutputContract
  │   ├── prompt_builder.py         # Synthesizes high-fidelity system prompts
  │   └── generator.py              # DeclarativeAgentGenerator compiling requirements to AgentDefinition
  ├── retrieval/
  │   ├── __init__.py
  │   ├── expansion.py              # Lightweight query expansion & negation detection
  │   └── hybrid.py                 # Retrieval coordinator wrapping BM25Index + expansion
  └── runner/
      ├── __init__.py
      ├── models.py                 # AgentExecutionTrace, Citation, AgentResponse
      ├── runner.py                 # Generic AgentRunner engine
      └── cli.py                    # Interactive chat interface
```

</specifics>

<canonical_refs>
## Canonical References
- `OceanAI_Jr_GenAI_Engineer_Campus_Recruitment_Assignment.pdf` § Mandatory Requirements 3, 4, 8.
- `.planning/PROJECT.md` — Core architectural values & anti-hallucination principles.
- `.planning/REQUIREMENTS.md` — GEN-01 to GEN-04, TOOL-01 to TOOL-04, RUN-01 to RUN-03.
- `.planning/ROADMAP.md` — Phase 2 success criteria.
- `.planning/phases/FORGE-01-document-ingestion-intake-interviewer-groundability-guard/01-VERIFICATION.md` — Ingestion & Groundability contracts.
</canonical_refs>

<verification_plan>
## Phase 2 Verification Plan
1. **Tool Unit Tests:** Test calculator AST safety (rejection of `__import__`, `eval`, arbitrary calls), CSV lookup traversal protection, date tool formatting, and weather API SSRF protection (rejection of localhost, 127.0.0.1, 169.254.169.254, non-HTTPS).
2. **Tool Attachment Tests:** Verify that attempting to attach weather tool to HR assistant fails, while attaching to maritime voyage assistant succeeds.
3. **Agent Generator Tests:** Generate `AgentDefinition` from Phase 1 requirements; assert schema validity, system prompt synthesis, and complete transfer of unsupported requirements to refusal boundaries.
4. **Retrieval Expansion Tests:** Verify synonym expansion retrieves relevant chunks where raw BM25 missed (e.g. "vacation" -> "annual leave").
5. **Generic Runner Unit Tests:** Test loading agent definition, executing grounded queries, citing real chunk IDs, refusing out-of-scope queries, and recording execution traces.
6. **Live Model Integration Test:** Run multi-turn conversation using local Ollama (`llama3.2:3b`) on both an HR agent and a Maritime spares agent.
7. **Regression Suite:** All 54 Phase 0 and Phase 1 tests must continue to pass 100%.
</verification_plan>
