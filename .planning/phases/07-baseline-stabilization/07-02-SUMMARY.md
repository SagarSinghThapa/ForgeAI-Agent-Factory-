# Phase 7, Plan 07-02 Summary: Test Infrastructure Isolation

**Completed:** 2026-11-25
**Commit:** `9b8789b` (`test(isolation): register live_llm and browser_e2e markers and isolate offline contract tests`)
**Requirements:** `BASE-04`

## Changes Implemented

1. **Pytest Marker Registration**
   - Declared `live_llm` and `browser_e2e` markers under `[tool.pytest.ini_options]` in `pyproject.toml`.
   - Applied `@pytest.mark.live_llm` to live Ollama integration tests in:
     - `tests/test_groundability.py::test_live_ollama_groundability_if_online`
     - `tests/test_phase2_multi_domain.py::test_live_ollama_generic_runner_if_online`
     - `tests/test_phase3_multi_domain.py::test_phase3_live_ollama_eval_run_if_online`
     - `tests/test_phase4_end_to_end.py::test_phase4_live_ollama_optimization`
   - Applied module-level `pytestmark = pytest.mark.browser_e2e` to Playwright browser test modules:
     - `tests/test_ui_readiness_badges.py`
     - `tests/test_ui_eval_accordion_error.py`
     - `tests/test_ui_chat_live.py`

2. **Offline Isolation of API & Frontend Contract Tests**
   - In `tests/test_api_endpoints.py` (`test_api_live_agent_chat_grounded` and `test_api_live_agent_chat_refusal`) and `tests/test_frontend_integration.py` (`test_frontend_can_consume_real_backend`), cleared `forge.api.routes.chat._runner_cache`, monkeypatched `chat.get_active_llm_client` with a deterministic `_OfflineMockLLMClient(BaseLLMClient)`, and monkeypatched `httpx.AsyncClient.post` to assert zero outbound network calls while keeping all response, citation, refusal, latency, and Pydantic contract assertions strict.

## Verification

- `.\.venv\Scripts\pytest.exe -m "not live_llm and not browser_e2e" -q --timeout=60` → **213 passed, 11 deselected** in 10.93s.
- `.\.venv\Scripts\pytest.exe -m live_llm --collect-only -q` → **4/224 tests collected**, 0 marker warnings.
- `.\.venv\Scripts\pytest.exe -m browser_e2e --collect-only -q` → **7/224 tests collected**, 0 marker warnings.
