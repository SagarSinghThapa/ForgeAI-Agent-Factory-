# Plan 10-02 Summary — Real NVIDIA Nemotron Acceptance

**Phase:** 10 (v1.1 Phase 4: Evaluation Integrity & End-to-End Acceptance)  
**Plan:** `10-02`  
**Status:** Complete  
**Commit:** `50042a3` (`test(e2e): verify full Nemotron College Placement browser-to-agent acceptance and failure preservation`)  
**Requirements:** `EVALV11-03`, `EVALV11-04`

## What Was Built & Verified
- `tests/test_api_endpoints.py`: Added `test_manager_preserves_failed_and_cancelled_run_evidence` to verify 429/timeout/cancellation evidence is preserved on disk and surfaced honestly via API status.
- `scripts/verify_new_run_e2e.py`: Updated for Phase 10 College Placement Assistant acceptance (`college_placement_nemotron_<ts>`), selecting `nemotron::nvidia/nemotron-3.5-lightning-30b-a3b`, uploading the 3 synthetic TXT documents (`internship_rules.txt`, `offer_guidelines.txt`, `placement_policy.txt`), exercising `Live Bridge Chat` (grounded CGPA citation + unsupported salary-guarantee refusal), inspecting persisted artifacts, and executing standalone `runnable_agent/` (`AgentDefinition.load`, `BM25Index.load`, `AgentRunner.run_turn`).

## Live Acceptance Run (`college_placement_nemotron_1795616971`)
- **Pre-run smoke test:** `pytest tests/test_factory_orchestrator.py -m live_llm -v --timeout=90` — **1 passed in 16.21s**.
- **Full Browser-to-Factory-to-Agent E2E (`scripts/verify_new_run_e2e.py`):** **PASSED** in **198.36s** (`Run Status: completed`).
- **Execution Mode:** `model_assisted` (`nemotron` / `nvidia/nemotron-3.5-lightning-30b-a3b`, `fallback_used: false`).
- **Model Telemetry:** `64` LLM calls, `0` retries, `189,121.47 ms` LLM latency, `94,663` prompt tokens, `20,175` completion tokens, `0` reasoning tokens.
- **Dataset & Scores:** `22` total cases (`17` dev, `5` held-out); baseline dev pass rate `0.765` -> final dev pass rate `0.765` (iteration 1 regressed to `0.294` and was rejected/rolled back; iteration 2 stopped with `NO_VIABLE_PATCH_REMAINING`); held-out pass rate `0.600`; readiness verdict `needs_human_review`.
- **Standalone Bundle & Live Bridge Chat:** Grounded `7.0` CGPA answer with `placement_policy.txt` citation and refusal protocol verified in browser and standalone `runnable_agent/`.
