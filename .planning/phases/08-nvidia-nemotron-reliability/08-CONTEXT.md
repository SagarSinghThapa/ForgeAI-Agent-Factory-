# Phase 8 (v1.1 Phase 2): NVIDIA Nemotron Reliability - Context

**Gathered:** 2026-11-25
**Status:** Ready for planning (`/gsd-plan-phase 8`)

<domain>
## Phase Boundary

Phase 8 hardens ForgeAI's hosted NVIDIA Nemotron adapter (`forge/core/llm/nemotron.py`), configuration defaults (`forge/core/config.py`, `.env.example`), telemetry base contract (`forge/core/llm/base.py`), and provider resolver (`forge/core/llm/factory.py`) against live `https://integrate.api.nvidia.com/v1` behavior while keeping local `OllamaClient` fully functional and offline suites green:

1. Validate `NVIDIA_API_KEY` securely from `Settings` / `.env` without exposing secrets in logs, errors, or health reports.
2. Update the default `nvidia_model` from absent `nvidia/llama-3.1-nemotron-70b-instruct` to catalog-verified `nvidia/nemotron-3.5-lightning-30b-a3b`.
3. Handle `nemotron-3.5-lightning-30b-a3b` reasoning tokens safely: disable thinking for structured JSON calls and enforce `>= 2048` `max_tokens` for reasoning completions, failing explicitly on empty/truncated content (`ProviderSchemaError`).
4. Add bounded exponential backoff retries (max 3 attempts) with jitter and `Retry-After` handling for `429` / transient `5xx` / transient timeouts, raising typed provider errors cleanly.
5. Implement strict `resolve_llm_client(provider, model_name, strict=True)` and update `get_active_llm_client()` to honor `settings.llm_provider` (`nemotron` default) with zero silent Ollama or `None` substitution on explicit selection.
6. Capture real per-client inference telemetry (`call_count`, `latency_ms`, `prompt_tokens`, `completion_tokens`, `reasoning_tokens`, provider/model) on `BaseLLMClient` while keeping `complete() -> str` compatible.

*(Out of scope for Phase 8: rewriting `AgentFactoryOrchestrator`, `IntakeInterviewer`, `GroundabilityGuard`, `RunExecutionManager`, or `HonestReporter` — those belong to Phase 9; UI changes belong to Phase 11.)*

</domain>

<decisions>
## Implementation Decisions

### 1. Model Compatibility, Reasoning Tokens & Token Budgets (`LLM-02`, `LLM-03`)
- **D-01 (Catalog-Verified Default Model):** Change `Settings.nvidia_model` in `forge/core/config.py` and `NVIDIA_MODEL` in `.env.example` from `nvidia/llama-3.1-nemotron-70b-instruct` (absent from `/v1/models`) to `nvidia/nemotron-3.5-lightning-30b-a3b` (confirmed present among 30 live catalog models on `integrate.api.nvidia.com/v1`).
- **D-02 (Thinking Mode Split & Minimum Reasoning Budget):** Based on live probe behavior of `nvidia/nemotron-3.5-lightning-30b-a3b`:
  - Structured JSON calls (`complete_structured()`) pass thinking-disabled inference options (`chat_template_kwargs={"enable_thinking": False}`) so the model emits compact valid JSON without burning tokens in `reasoning_content` (observed: 10 completion tokens, `reasoning_tokens=0`).
  - General completions (`complete()`) enforce a safe floor (`max(max_tokens, 2048)`) whenever thinking is active so reasoning tokens (~200–400+) do not starve final answer generation (`content`).
- **D-03 (No Silent Empty Returns):** Inspect both `choices[0].finish_reason` and `choices[0].message.content`. If `content` is empty/whitespace-only or truncated (`finish_reason == "length"` with empty `content`), raise `ProviderSchemaError` describing token exhaustion/truncation instead of returning `""` or falling back to raw `reasoning_content` as the answer.

### 2. Structured JSON & Pydantic Validation (`LLM-04`)
- **D-04 (Clean JSON Extraction & Schema Enforcement):** `BaseLLMClient.complete_structured()` continues using `extract_json_payload()` + `schema.model_validate()` with bounded retries (`max_retries=2`), while permitting clean internal opt-in to structured/non-thinking execution on `NVIDIANemotronClient` without breaking the abstract `complete(prompt, system_prompt, temperature, max_tokens) -> str` contract required by existing mocks/subclasses (`OllamaClient`, `_OfflineMockLLMClient`, `DummyLLMClient`).

### 3. Explicit Errors, Bounded Retries & Rate Limits (`LLM-05`)
- **D-05 (Retryable vs Non-Retryable Error Classification):**
  - Retry up to **3 total attempts** with bounded exponential backoff + jitter (and honoring numeric `Retry-After` response headers capped cleanly within timeout budgets) for transient failures: HTTP `429`, HTTP `502`/`503`/`504`, `httpx.TimeoutException`, and transient `httpx.ConnectError`.
  - Fail immediately without retrying on non-transient configuration/auth/client errors: missing `NVIDIA_API_KEY` or HTTP `401`/`403` -> `ProviderConnectionError`; malformed `400`/`404` -> `LLMProviderError`; empty/truncated output -> `ProviderSchemaError`.
  - After retry exhaustion, raise the specific typed exception (`ProviderRateLimitError`, `ProviderTimeoutError`, `ProviderConnectionError`, or `LLMProviderError`).

### 4. Strict Provider Selection & Ollama Compatibility (`LLM-06`)
- **D-06 (Honor Configured/Explicit Provider Strictly):**
  - Introduce `resolve_llm_client(provider=None, model_name=None, strict=True) -> Optional[BaseLLMClient]` in `forge/core/llm/factory.py`.
  - Update `get_active_llm_client(preferred_model=None)` so default resolution honors `settings.llm_provider` (`nemotron` primary by default when `NVIDIA_API_KEY` is present, falling through only as appropriate when unconfigured unless `strict=True`, and selecting `ollama` only when configured or explicitly requested).
  - When `provider` is explicitly specified (e.g., `"nemotron"` or `"ollama"`) or `strict=True`, **never** silently substitute the other provider or return `None`: fail loudly with `ProviderConnectionError` / `ValueError` if credentials are missing, Ollama is offline, or an unknown provider string is given.
  - Keep `OllamaClient` (`forge/core/llm/ollama.py`) and local Ollama dev/live tests (`@pytest.mark.live_llm`) 100% functional.

### 5. Real Inference Telemetry & Secret Hygiene (`LLM-01`)
- **D-07 (Non-Breaking `BaseLLMClient` Telemetry State):** Track per-client telemetry on `BaseLLMClient` (e.g., `call_count`, `retry_count`, `total_latency_ms`, `last_latency_ms`, `total_prompt_tokens`, `total_completion_tokens`, `total_reasoning_tokens`, `provider_name`, `model_name`, and `reset_telemetry()` / `get_telemetry()`), populated from actual HTTP responses in both `NVIDIANemotronClient` and `OllamaClient` while preserving `complete() -> str` compatibility for all existing callers.
- **D-08 (Strict API Key Redaction):** `NVIDIA_API_KEY` and `Authorization: Bearer ...` headers must never appear in exception messages, structured logs, telemetry dicts, `ProviderHealthReport`, or serialized files. `.env` remains uncommitted local state; `scripts/scan_secrets.py` must report 0 findings.

### 6. Provider Health Diagnostics
- **D-09 (Accurate Catalog & Auth Reporting):** `NVIDIANemotronClient.check_health()` checks exact/substring presence of `self.model` against the full `/v1/models` ID list (30+ models) rather than an unlabeled truncated slice, reports `ONLINE` / `MODEL_NOT_FOUND` / `ERROR` / `OFFLINE` with measured `latency_ms`, and reports HTTP `401`/`403` cleanly without leaking credentials.

</decisions>

<risks>
## Phase 8 Risks & Mitigations

1. **Test Contract Coupling on `get_active_llm_client()`:** `forge/api/routes/chat.py`, `tests/test_chat_response_quality.py`, `tests/test_api_endpoints.py`, and `tests/test_frontend_integration.py` import or monkeypatch `chat.get_active_llm_client`. Any factory signature or default precedence change must preserve `get_active_llm_client(preferred_model=...)` backward compatibility while ensuring live/unmocked runs honor `settings.llm_provider`.
2. **Existing Retry Test Timing (`tests/test_llm_providers.py`):** Adding backoff sleeps inside `NVIDIANemotronClient.complete()` can slow mocked HTTP `429` unit tests unless tests pass `retry_delay` overrides or `asyncio.sleep` is bounded/patchable cleanly.
3. **NVIDIA Reasoning Parameter Compatibility Across Catalog Models:** `chat_template_kwargs: {"enable_thinking": False}` worked on `nvidia/nemotron-3.5-lightning-30b-a3b` in live testing, but alternative NVIDIA catalog models (if configured by user via `model_name`) might reject non-standard parameters or already omit thinking. Support clean fallback or configurable flag if a non-3.5 model rejects `chat_template_kwargs`.
4. **Long Live Rate-Limit / Timeout Tail Latency:** Retrying 3 times with 60s timeout per attempt could approach 180s in worst-case failure paths. Keep retry backoff compact (e.g., `1s`, `2s`, capped `Retry-After`) and bound per-request verification tests with explicit pytest timeouts.
5. **Running Background Daemons:** FastAPI (`:8000`) and Next.js (`:3000`) dev servers may remain running across sessions; do not spawn duplicate listeners or leak keys into process logs.

</risks>

<acceptance_criteria>
## Blocking Acceptance Criteria (Phase 8 Completion Gates)

1. **Configuration & Model Default (`LLM-01`, `LLM-02`):**
   - `forge/core/config.py` and `.env.example` default `nvidia_model` / `NVIDIA_MODEL` to `nvidia/nemotron-3.5-lightning-30b-a3b`.
   - `NVIDIANemotronClient.check_health()` against `integrate.api.nvidia.com/v1/models` returns `ProviderStatus.ONLINE`, confirms `nvidia/nemotron-3.5-lightning-30b-a3b` is supported, and reports real latency without printing or leaking `NVIDIA_API_KEY`.
2. **Reasoning Budget & Empty/Truncation Protection (`LLM-03`, `LLM-04`):**
   - Mocked unit tests verify empty `content` or `finish_reason="length"` with `reasoning_content`-only exhaustion raises `ProviderSchemaError` cleanly.
   - Live `@pytest.mark.live_llm` tests verify both standard text completion (`complete()`) and Pydantic `complete_structured()` succeed against `nvidia/nemotron-3.5-lightning-30b-a3b` with non-empty valid structured outputs and recorded token/latency telemetry.
3. **Bounded Retries & Typed Exceptions (`LLM-05`):**
   - Mocked unit tests verify missing key / HTTP `401` raises `ProviderConnectionError` immediately (no retry), HTTP `429` honors bounded retries (up to 3 attempts / `Retry-After`) before succeeding or raising `ProviderRateLimitError`, HTTP `503` retries cleanly, and `TimeoutException` retries then raises `ProviderTimeoutError`.
4. **Strict Provider Resolution & Ollama Compatibility (`LLM-06`):**
   - Unit tests verify `resolve_llm_client("nemotron", strict=True)` fails fast on missing key (never falling back to Ollama or `None`), `resolve_llm_client("ollama", strict=True)` returns `OllamaClient` or fails when offline without silent substitution, `resolve_llm_client("unknown")` raises `ValueError`, and `get_active_llm_client()` honors `settings.llm_provider` (`nemotron` primary).
   - Existing `@pytest.mark.live_llm` Ollama checks and fast offline test suite (`pytest -m "not live_llm and not browser_e2e"`) pass 100% with zero regressions.
5. **Secret Safety & Baseline Preservation:**
   - `python scripts/scan_secrets.py` reports 0 secret findings; historical demonstration checksums remain 100% untouched.

</acceptance_criteria>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing Phase 8:**
- `.planning/PROJECT.md`
- `.planning/REQUIREMENTS.md` (`LLM-01..06`, lines 150–157)
- `.planning/ROADMAP.md` (`Phase 8 / v1.1 Phase 2`, lines 168–180)
- `.planning/phases/07-baseline-stabilization/07-VERIFICATION.md`
- `.planning/codebase/INTEGRATIONS.md` & `.planning/codebase/CONCERNS.md`
- `forge/core/config.py` & `.env.example`
- `forge/core/errors.py`
- `forge/core/llm/base.py`
- `forge/core/llm/nemotron.py`
- `forge/core/llm/ollama.py`
- `forge/core/llm/factory.py`
- `forge/api/routes/chat.py` (caller of `get_active_llm_client`)
- `tests/test_llm_providers.py` & `tests/test_chat_response_quality.py`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `forge/core/llm/base.py`: Already defines `BaseLLMClient`, `ProviderStatus`, `ProviderHealthReport`, `LLMProviderError`, `ProviderConnectionError`, `ProviderTimeoutError`, `ProviderRateLimitError`, `ProviderSchemaError`, `extract_json_payload()`, and `complete_structured()`.
- `forge/core/llm/nemotron.py`: Already implements OpenAI-compatible `httpx.AsyncClient` requests to `/chat/completions` and `/models`.
- `forge/core/llm/ollama.py`: Implements `OllamaClient` over `/api/chat` and `/api/tags`.
- `tests/test_llm_providers.py`: Has mocked `httpx.AsyncClient` unit tests ready to expand with retry, truncation, telemetry, and strict resolver suites.

### Established Patterns
- All custom exceptions inherit `ForgeBaseException` with `ErrorTaxonomy` codes in `forge/core/errors.py`.
- Live network tests are isolated under `@pytest.mark.live_llm` (established in Phase 7) so `pytest -m "not live_llm and not browser_e2e"` runs cleanly offline in ~10s.
- Structured telemetry relies on `time.perf_counter()` elapsed milliseconds and Pydantic `BaseModel` schemas.

### Integration Points
- `forge/core/llm/factory.py` (`get_active_llm_client` + new `resolve_llm_client`) is the single entry point for Phase 8 tests and upcoming Phase 9 wiring into `RunExecutionManager` / `AgentFactoryOrchestrator`.
- `forge/api/routes/chat.py` calls `get_active_llm_client(preferred_model=...)` on first chat turn per run.

</code_context>

<specifics>
## Specific Ideas

- Live probe observed against `https://integrate.api.nvidia.com/v1` (2026-11-25):
  - `/models` returned 30 models (`nvidia/nemotron-3.5-lightning-30b-a3b` present; `nvidia/llama-3.1-nemotron-70b-instruct` absent).
  - `nvidia/nemotron-3.5-lightning-30b-a3b` with `max_tokens=256` returned HTTP 200 with `finish_reason="length"`, `reasoning_tokens=256`, `reasoning_content` length 951, and `content=""`.
  - With `max_tokens=1024`, it returned HTTP 200 `finish_reason="stop"`, `reasoning_tokens=213`, and valid `content`.
  - With `chat_template_kwargs={"enable_thinking": False}` and `max_tokens=512`, it returned HTTP 200 `finish_reason="stop"`, `reasoning_tokens=0`, `completion_tokens=10`, and crisp valid JSON `{\n  "status": "ok"\n}`.

</specifics>

<deferred>
## Deferred Ideas

- **Async Orchestrator, Intake & Groundability Injection (`FACT-01..06`):** Wiring `resolve_llm_client()` into `RunExecutionManager`, `AgentFactoryOrchestrator`, `IntakeInterviewer`, `GroundabilityGuard`, `AgentRunner`, `SemanticJudge`, and `HonestReporter` stays strictly in **Phase 9**.
- **Google Gemini Provider:** Deferred unless NVIDIA Nemotron fails Phase 8/9 acceptance criteria (per project strategy in `REQUIREMENTS.md` `LLM-06`).
- **Cloud Persistence & UI Conversation Workspace:** Deferred to **Phases 11–12**.

</deferred>

---

*Phase: 08-nvidia-nemotron-reliability*
*Context gathered: 2026-11-25*
