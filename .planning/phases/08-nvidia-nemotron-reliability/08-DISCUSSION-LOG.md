# Phase 8: NVIDIA Nemotron Reliability - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in `08-CONTEXT.md` — this log preserves the alternatives considered.

**Date:** 2026-11-25
**Phase:** 08-nvidia-nemotron-reliability
**Areas discussed:** Model compatibility & reasoning budget, strict provider resolution & Ollama fallback, bounded retries & error semantics, live inference telemetry interface

---

## 1. Model Compatibility & Reasoning-Token Budget

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Default config to `nvidia/nemotron-3.5-lightning-30b-a3b`; disable thinking for structured JSON calls and enforce >=2048 `max_tokens` for reasoning calls | ✓ |
| Option 2 | Default to `nvidia/nemotron-3.5-lightning-30b-a3b` with thinking always enabled and 4096 `max_tokens` | |
| Option 3 | Default to `nvidia/nemotron-3.5-lightning-30b-a3b` with thinking disabled globally across all calls | |

**User's choice:** Option 1 (`enable_thinking=False` for structured JSON calls; `>= 2048` `max_tokens` floor for reasoning calls).
**Notes:** Informed by live NVIDIA endpoint probe showing `nvidia/nemotron-3.5-lightning-30b-a3b` hits `finish_reason="length"` and empty `content` at `max_tokens=256`, vs 10-token clean JSON when `chat_template_kwargs.enable_thinking=False`.

---

## 2. Strict Provider Selection & Fallback Precedence

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Honor `settings.llm_provider` (`nemotron` default) in `get_active_llm_client()` and add strict `resolve_llm_client(provider, model_name, strict=True)` with zero silent Ollama/`None` fallback on explicit selection | ✓ |
| Option 2 | Keep Ollama-first probing in `get_active_llm_client()` for existing chat compatibility, and use strict resolution only in new `resolve_llm_client()` | |
| Option 3 | Enforce strict Nemotron-only resolution unless `provider='ollama'` is explicitly passed | |

**User's choice:** Option 1.
**Notes:** Fixes the current inversion where `factory.py` ignores `settings.llm_provider="nemotron"` whenever local Ollama is online on `127.0.0.1:11434`.

---

## 3. Bounded Retries, Rate Limits & Error Semantics

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Up to 3 attempts with bounded exponential backoff + jitter on HTTP `429`/`5xx`/timeouts (honoring `Retry-After`), and raise `ProviderSchemaError` if content is empty or truncated by reasoning tokens | ✓ |
| Option 2 | Fast-fail with max 1 retry on transient `5xx`/timeouts only; raise `ProviderRateLimitError` immediately on `429` | |
| Option 3 | Aggressive 5-attempt backoff schedule prioritizing completion under heavy rate limiting | |

**User's choice:** Option 1.
**Notes:** Non-retryable `401`/`403`/missing key fail immediately with `ProviderConnectionError` without credential leakage.

---

## 4. Inference Telemetry Capture Interface

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Record per-client call count, last/cumulative `latency_ms`, and token usage (`prompt`, `completion`, `reasoning`) on `BaseLLMClient` telemetry state while keeping `complete() -> str` signature compatible | ✓ |
| Option 2 | Return a wrapper dataclass from a new `complete_with_telemetry()` method instead of client-level accumulators | |
| Option 3 | Emit structured logs only in Phase 8 and defer telemetry objects to Phase 9 | |

**User's choice:** Option 1.
**Notes:** Prepares real call-count and token telemetry cleanly for Phase 9 `AgentFactoryOrchestrator` and `HonestReporter` without breaking any existing callers or mock stubs.

---

## Agent's Discretion

- Exact exponential backoff base delay / jitter bounds (must stay fast and testable in offline unit suites).
- Exact fallback behavior if an alternate NVIDIA catalog model ignores or rejects `chat_template_kwargs`.

## Deferred Ideas

- Phase 9 async orchestrator/intake/groundability provider wiring (`FACT-01..06`).
- Gemini integration unless NVIDIA fails acceptance criteria (`LLM-06`).
- Phase 11–12 conversational workspace UI and durable persistence.
