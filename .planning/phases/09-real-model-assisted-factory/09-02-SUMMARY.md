# Phase 9, Plan 09-02 Summary: Async Intake, Groundability & Model Execution

**Completed:** 2026-11-25
**Commit:** `f217ad9` (`feat(factory): wire async LLM calls into Intake and GroundabilityGuard with strict error propagation`)
**Requirements:** `FACT-02`, `FACT-03`, `FACT-04`, `FACT-05`

## Changes Implemented

1. **Native Async LLM Paths (Preserving Sync CLI Compatibility)**
   - Added `generate_questions_async()`, `conduct_interview_async()`, and `synthesize_requirements_async()` calling `await self.llm_client.complete()` in `forge/intake/interviewer.py`, propagating provider errors explicitly when `llm_client` is configured while retaining sync methods for CLI/unit tests.
   - Normalized integer `question_id` and singular `"refusal"` category outputs returned by live Nemotron models in `_parse_questions_payload()`.
   - Fixed `format_untrusted_document(..., metadata={"source": ...})` in `forge/guard/checker.py` (resolving the `TypeError` that caused silent fallback) and added `assess_capability_async()` / `evaluate_requirements_async()` calling `await self.llm_client.complete()` while keeping `_enforce_security_and_grounding_invariants()` deterministic.

2. **Orchestrator & Runner Strict Error Propagation**
   - Updated `AgentFactoryOrchestrator` (`forge/factory/orchestrator.py`) to call `conduct_interview_async()`, `synthesize_requirements_async()`, inject `llm_client=self.llm_client` into `GroundabilityGuard`, call `evaluate_requirements_async()`, and pass `raise_on_llm_error=(self.llm_client is not None)` to `AgentRunner`.
   - Added `raise_on_llm_error: bool = False` in `forge/runner/runner.py` so factory stages fail explicitly on mid-run LLM errors while live chat (`chat.py`) retains graceful fallback.
   - Enhanced `NVIDIANemotronClient` (`forge/core/llm/nemotron.py`) to automatically apply `enable_thinking=False` (with safe HTTP 400 fallback) on JSON-contract prompts so `GroundabilityGuard` / `IntakeInterviewer` / `AgentRunner` / `SemanticJudge` avoid 2048-token reasoning exhaustion.

## Verification

- `.\.venv\Scripts\pytest.exe tests/test_intake.py tests/test_groundability.py tests/test_factory_orchestrator.py tests/test_factory_resilience.py tests/test_runner.py -m "not live_llm" -v --timeout=60` → **32 passed, 1 deselected** in 4.35s.
