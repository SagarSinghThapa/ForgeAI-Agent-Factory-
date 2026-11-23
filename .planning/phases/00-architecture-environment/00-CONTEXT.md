# Phase 0: Architecture, Environment, GSD Setup & Orchestra Reuse Audit — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 0 establishes the isolated, reproducible engineering foundation for ForgeAI. It delivers:
- An isolated Python 3.11 environment with clean dependency manifest.
- Configurable dual LLM provider interface (NVIDIA Nemotron + Ollama) with real diagnostic probes.
- Audited and adapted security utilities (path traversal protection, untrusted data taint containment, payload bounds, ReDoS checks).
- An explicit, lightweight typed state machine replacing heavy orchestration frameworks.
- Baseline automated test harness with real test executions.
- Zero implementation of Phase 1 application features (document ingestion, intake, agent generation remain strictly deferred to subsequent phases).

</domain>

<decisions>
## Implementation Decisions

### 1. Orchestra Independence & Component Reuse
- **D-01: Complete Code Independence:** ForgeAI is a standalone codebase located entirely in `D:\forge ai\`. It has no runtime dependency on Orchestra.
- **D-02: Audited Reuse Only:** Port only validated, self-contained components from Orchestra:
  - `MCPGateway` & `BaseTool` (tool registration, schema validation, payload limits, timeouts).
  - Security utilities (`resolve_safe_path`, ReDoS regex checking).
  - Adapt all ported code to strict Pydantic v2 and Python 3.11+ type annotations.
- **D-03: Independent Test Suite:** Write new, standalone unit tests in `tests/` specifically verifying the ported components in isolation.

### 2. LLM Provider Architecture & Diagnostics
- **D-04: Unified Provider Abstraction:** Define `BaseLLMClient` with asynchronous methods:
  - `complete(prompt, system_prompt, temperature, max_tokens) -> str`
  - `complete_structured(prompt, schema: Type[BaseModel], system_prompt) -> BaseModel`
  - `check_health() -> ProviderHealthReport`
- **D-05: Provider Implementations:**
  - `NVIDIANemotronClient`: Hosted OpenAI-compatible client connecting to `https://integrate.api.nvidia.com/v1`, authenticated via `NVIDIA_API_KEY`, defaulting to `nvidia/llama-3.1-nemotron-70b-instruct`.
  - `OllamaClient`: Local Ollama HTTP client connecting to `http://localhost:11434/v1` or `/api/chat`.
- **D-06: Honest Availability Rule:** Never mock or assume Ollama availability. If the daemon is inactive or the specified model is not downloaded, report `status: OFFLINE / MODEL_UNAVAILABLE` honestly.
- **D-07: Typed Error Taxonomy:** Standardize provider exceptions under `LLMProviderError`: `ProviderConnectionError`, `ProviderTimeoutError`, `ProviderRateLimitError`, and `ProviderSchemaError`.
- **D-08: Diagnostic CLI Tool:** Deliver `forge/core/llm/diagnostics.py` as an executable CLI script to probe connectivity, latency, model versions, and structured JSON generation.

### 3. Orchestration: Explicit State Machine vs. LangGraph
- **D-09: Lightweight State Machine Preferred:** Use an explicit, typed state machine (`forge/core/state_machine.py`) rather than LangGraph.
  - *Rationale:* LangGraph introduces heavy external dependencies, opaque internal state serialization, and unnecessary complexity for our linear/branching factory workflow. An explicit state machine provides 100% deterministic transition rules, clear transition guards, typed state dictionaries, and effortless unit testing without infrastructure bloat.

### 4. Multi-Layer Security & Prompt Injection Defense
- **D-10: Untrusted Data Framing:** Treat all retrieved documents as untrusted data. Retrieved chunks are isolated within rigid structural boundaries (e.g., `<untrusted_document id="..." source="...">`) with clear delimiter enforcement.
- **D-11: Least Privilege Tool Registry:** Tools possess strict permissions. No tool can execute arbitrary shell commands or access filesystem paths outside the project root.
- **D-12: Output Validation Gate:** Every agent output must validate against a strict Pydantic schema before consumption by downstream components or users.
- **D-13: Security Hardening Utilities:** Port and extend `resolve_safe_path` (blocking directory traversal `../`), argument size caps (5MB max), and ReDoS regex safety checks.

### 5. Environment & Dependencies
- **D-14: Minimal Footprint:** Keep dependencies strictly lean:
  - `fastapi`, `uvicorn`, `pydantic>=2.7`, `pydantic-settings`, `httpx`, `jsonschema`
  - `pypdf`, `python-docx`, `numpy` (ready for Phase 1 ingestion)
  - `pytest`, `pytest-asyncio`, `pytest-cov`
  - Avoid Celery, Redis, Docker, and cloud-hosted vector databases.

</decisions>

<specifics>
## Specific Requirements & Design Elements

- **Project Scaffolding:**
  ```text
  forge/
    ├── __init__.py
    ├── core/
    │   ├── __init__.py
    │   ├── config.py         # Pydantic BaseSettings (.env loading)
    │   ├── errors.py         # Standard ErrorTaxonomy & exceptions
    │   ├── logging.py        # Structured JSON logger & scrubber
    │   ├── state_machine.py  # Explicit typed state machine
    │   ├── llm/
    │   │   ├── __init__.py
    │   │   ├── base.py       # BaseLLMClient interface & schemas
    │   │   ├── nemotron.py   # NVIDIA Nemotron client implementation
    │   │   ├── ollama.py     # Local Ollama client implementation
    │   │   └── diagnostics.py# Real provider connectivity diagnostics
    │   └── security/
    │       ├── __init__.py
    │       ├── path_guard.py # resolve_safe_path traversal protection
    │       ├── sanitizers.py # Secret scrubbing & delimiter framing
    │       └── redos_guard.py# ReDoS regex vulnerability detector
    └── tools/
        ├── __init__.py
        ├── base.py           # BaseTool & ToolRegistration schemas
        └── gateway.py        # MCPGateway with schema validation & limits
  tests/
    ├── conftest.py
    ├── test_core_config.py
    ├── test_core_security.py
    ├── test_mcp_gateway.py
    ├── test_llm_providers.py
    └── test_state_machine.py
  ```

- **Environment Template (`.env.example`):**
  Defines `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_MODEL`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `LLM_PROVIDER` (defaulting to `nemotron` with fallback to `ollama`), `ENVIRONMENT`, and `LOG_LEVEL`.

</specifics>

<canonical_refs>
## Canonical References

- `OceanAI_Jr_GenAI_Engineer_Campus_Recruitment_Assignment.pdf` — Primary authoritative source of requirements.
- `.planning/PROJECT.md` — Core values, architecture, and project context.
- `.planning/REQUIREMENTS.md` — 36 checkable requirements across all phases.
- `.planning/ROADMAP.md` — 7-phase roadmap and phase milestones.
- `.planning/risks.md` — Initial risk register.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets (from scratch/Orchestra):
- `app/developer/mcp/gateway.py` → Refactor into `forge/tools/gateway.py`
- `app/developer/mcp/tools/base.py` → Refactor into `forge/tools/base.py`
- `app/developer/mcp/utils/safe_path.py` → Port to `forge/core/security/path_guard.py`
- `app/developer/logging.py` → Port secret scrubbing to `forge/core/security/sanitizers.py`

</code_context>

<verification_plan>
## Phase 0 Verification Plan

1. **Virtual Environment Verification:** `.venv` is created; `python -m pytest --version` succeeds.
2. **Dependency Verification:** All packages from `requirements.txt` are installed without version conflicts.
3. **Security Test Verification:** `pytest tests/test_core_security.py` passes 100% (path traversal attempts blocked, ReDoS patterns caught, argument payload bounds enforced).
4. **Tool Gateway Verification:** `pytest tests/test_mcp_gateway.py` passes 100% (valid schemas execute, invalid schemas reject, execution timeout enforced).
5. **State Machine Verification:** `pytest tests/test_state_machine.py` passes 100% (valid transitions advance, invalid transitions raise typed errors, state history preserved).
6. **LLM Provider & Diagnostics Verification:** `pytest tests/test_llm_providers.py` passes with mocked and live provider fixtures; `python -m forge.core.llm.diagnostics` executes cleanly and outputs structured health telemetry.

</verification_plan>
