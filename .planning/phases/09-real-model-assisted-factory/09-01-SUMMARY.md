# Phase 9, Plan 09-01 Summary: Provider Selection & Factory Injection

**Completed:** 2026-11-25
**Commit:** `6bc4dbd` (`feat(api): wire strict LLM provider resolution from Next.js into FastAPI factory start and resume`)
**Requirements:** `FACT-01`, `FACT-05`

## Changes Implemented

1. **Next.js Run Launcher Engine Selector**
   - Updated `web/src/components/runs/run-launcher.tsx` to replace hardcoded `"ollama"` provider submission with explicit `ENGINE_OPTIONS` defaulting to `nemotron` / `nvidia/nemotron-3.5-lightning-30b-a3b` while keeping local Ollama (`llama3.2:3b`, `qwen2.5:3b`) selectable.

2. **Strict FastAPI Provider Resolution on Start & Resume**
   - Updated `forge/api/routes/runs.py` (`create_run` defaults `"nemotron"` / `"nvidia/nemotron-3.5-lightning-30b-a3b"`) and mapped `ProviderConnectionError` / `LLMProviderError` to HTTP `503` (and `ValueError` to HTTP `400`) with `scrub_secrets()`.
   - Updated `RunExecutionManager.start_run()` and `resume_run()` in `forge/api/manager.py` to call `resolve_llm_client(provider=model_provider, model_name=model_name, strict=True)` before creating run directories, pass `llm_client=llm_client` into `AgentFactoryOrchestrator`, persist `model_provider`/`model_name` in `run_status.json`, restore them on `resume_run()`, and handle `asyncio.CancelledError` cleanly.

3. **Regression Tests**
   - Added fail-fast HTTP 503/400 tests, strict injection + resume preservation tests in `tests/test_api_endpoints.py`, mocked offline provider isolation in `tests/test_new_run_ingestion_safety.py`, and frontend launcher contract test in `tests/test_frontend_integration.py`.

## Verification

- `.\.venv\Scripts\pytest.exe tests/test_api_endpoints.py tests/test_new_run_ingestion_safety.py tests/test_frontend_integration.py -v --timeout=60` → **34 passed** in 5.17s.
- `npx tsc --noEmit`, `npm run lint`, `npm run build` in `web/` → **Exit 0**.
