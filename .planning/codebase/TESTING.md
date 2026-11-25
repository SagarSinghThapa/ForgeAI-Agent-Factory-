# Test Infrastructure & Verification Strategy

**Mapped:** 2026-11-25

---

## 1. Pytest Configuration (`pyproject.toml`)

- `asyncio_mode = "auto"`, `asyncio_default_fixture_loop_scope = "function"`, `pythonpath = ["."]`, `testpaths = ["tests"]`.
- **Important Behavioral Note:** `tests/test_api_endpoints.py::test_api_live_agent_chat_grounded` and `tests/test_frontend_integration.py::test_frontend_can_consume_real_backend` invoke `POST /api/runs/demo_a_hr_policy/chat`, which resolves `get_active_llm_client()`. Whenever local Ollama is running, those two tests execute live CPU inference (~35s each).

---

## 2. Test Suite Inventory (`tests/` — 38 Files)

| Category | Test Files | Execution Mode & Notes |
| :--- | :--- | :--- |
| **Core, Security & Providers** | `test_core_config.py`, `test_core_security.py`, `test_llm_providers.py`, `test_state_machine.py` | Fast offline unit tests + mocked `httpx.AsyncClient` provider tests. |
| **Ingestion & Retrieval** | `test_ingestion.py`, `test_indexer.py`, `test_retrieval_expansion.py` | Offline parsing, BM25 scoring, negation polarity. |
| **Intake, Guard & Generator** | `test_intake.py`, `test_groundability.py`, `test_generator.py`, `test_attachment_guard.py`, `test_tools.py`, `test_mcp_gateway.py` | Offline unit tests + `test_live_ollama_groundability_if_online` (currently silently falls back due to `format_untrusted_document` bug). |
| **Evaluation, Judge & Optimizer** | `test_eval_generator.py`, `test_eval_generator_naturalness.py`, `test_eval_harness.py`, `test_judge_deterministic.py`, `test_judge_semantic.py`, `test_failure_classifier.py`, `test_optimizer_loop.py`, `test_honest_reporter.py` | Offline unit/contract tests for eval quality, deterministic vetoes, debiasing logic, patching, and reporting. |
| **Runner & Live Chat** | `test_runner.py`, `test_chat_response_quality.py` | Offline unit + mocked `BaseLLMClient` API regression tests for error/timeout fallback and NVIDIA key guard. |
| **Factory & Upload Safety** | `test_factory_orchestrator.py`, `test_factory_resilience.py`, `test_new_run_ingestion_safety.py`, `test_unseen_acceptance.py` | Pipeline orchestration, lock guards, checkpoint resume, and same-file/traversal/duplicate upload safety (`10/10` passing). |
| **API & Frontend Contracts** | `test_api_endpoints.py`, `test_frontend_integration.py` | FastAPI `TestClient` checks + `web/.next` build & schema parity (2 chat tests hit live Ollama when online). |
| **Demonstrations & Audit** | `test_audit_verification.py`, `test_demonstrations.py` | Verifies Demo A & B math reconciliation, SHA-256 manifests, frozen datasets, and standalone `run.py` bundles. |
| **Live Ollama Integration** | `test_phase1_integration.py`, `test_phase2_multi_domain.py`, `test_phase3_multi_domain.py`, `test_phase4_end_to_end.py` | Require sequential execution with `--timeout=180` to `--timeout=300` on CPU (`llama3.2:3b`). |
| **Playwright Browser Suites** | `test_ui_readiness_badges.py`, `test_ui_eval_accordion_error.py`, `test_ui_chat_live.py` | Require healthy Next.js dev server (`:3000`) and FastAPI (`:8000`). Windows requires `WindowsProactorEventLoopPolicy`. |

---

## 3. Frontend Verification Gates (`web/`)

- `npx tsc --noEmit`: Strict TypeScript check.
- `npm run lint`: ESLint 8 + `eslint-config-next`.
- `npm run build`: Production static build (`web/.next/`). **Side Effect:** Running `npm run build` invalidates the `.next` module cache of an active `next dev` process, requiring a `next dev` restart before running Playwright tests against `:3000`.
