# Phase 8, Plan 08-01 Summary: Nemotron Model Compatibility & Structured Output

**Completed:** 2026-11-25
**Commit:** `dceda7c` (`fix(llm): update Nemotron 3.5 Lightning default, reasoning budgets, and truncation guards`)
**Requirements:** `LLM-01`, `LLM-02`, `LLM-03`, `LLM-04`

## Changes Implemented

1. **Catalog-Verified Model & Reasoning Budget Defaults**
   - Updated `Settings.nvidia_model` in `forge/core/config.py` and `NVIDIA_MODEL` in `.env.example` from absent `nvidia/llama-3.1-nemotron-70b-instruct` to catalog-verified `nvidia/nemotron-3.5-lightning-30b-a3b`.
   - Added configurable `Settings.nvidia_reasoning_min_tokens = 2048` (`NVIDIA_REASONING_MIN_TOKENS=2048`).
   - Updated `NVIDIANemotronClient.check_health()` to validate `self.model` against the full `/v1/models` catalog list and scrub error details with `scrub_secrets()`.

2. **Non-Breaking Structured JSON Mode & Truncation Rejection**
   - Added protected `_complete_structured_raw()` hook on `BaseLLMClient` (`forge/core/llm/base.py`) preserving `complete(...) -> str` signature compatibility across all existing subclasses and mocks.
   - Overrode `_complete_structured_raw()` on `NVIDIANemotronClient` (`forge/core/llm/nemotron.py`) to pass `chat_template_kwargs={"enable_thinking": False}` (with clean fallback if rejected by an alternate catalog model), while enforcing `max(max_tokens, self.reasoning_min_tokens)` for reasoning-enabled `complete()` calls.
   - Added `_extract_valid_content()` to reject empty/whitespace `content` and `finish_reason="length"` reasoning-token exhaustion with `ProviderSchemaError` rather than returning `""`.

3. **Unit, Negative & Security Tests**
   - Updated `tests/test_core_config.py` and added positive/negative/secret-scrubbing tests in `tests/test_llm_providers.py`.

## Verification

- `.\.venv\Scripts\pytest.exe tests/test_core_config.py tests/test_llm_providers.py -v --timeout=30` → **16 passed** in 1.97s.
