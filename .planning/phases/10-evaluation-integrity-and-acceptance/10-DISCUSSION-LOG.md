# Phase 10: Evaluation Integrity & End-to-End Acceptance - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in `10-CONTEXT.md` — this log preserves the alternatives considered.

**Date:** 2026-11-25
**Phase:** 10-evaluation-integrity-and-acceptance
**Areas discussed:** Live acceptance call budget, evaluation naturalness & provenance assertions, browser-to-factory-to-agent E2E path, failure-handling & evidence preservation

---

## 1. Bounded Cost Budget for Live College Placement Acceptance

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Run full College Placement acceptance with `min_eval_cases=20` (`20` dev + `6` held-out) and `max_iterations=3` under a single sequential budget cap (`600s` timeout, zero parallel hosted runs), preceded by a small smoke check | ✓ |
| Option 2 | Cap optimizer iterations at `max_iterations=2` for the live hosted acceptance run while keeping `min_eval_cases=20` | |
| Option 3 | Run with `min_eval_cases=20` and `max_iterations=1` | |

**User's choice:** Option 1.

---

## 2. Evaluation Question Naturalness & Provenance Verification

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Enforce automated assertions for `>= 20` evidence-backed cases, zero duplicate questions, zero synthetic/header leakage, 100% valid `chunk_id` provenance, and strict `dev` vs `held_out` isolation | ✓ |
| Option 2 | Rely solely on `EvaluationGenerator`'s internal rejection log without additional acceptance assertions | |

**User's choice:** Option 1.

---

## 3. Browser-to-Factory-to-Agent Acceptance Path

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Execute the full acceptance workflow via real Playwright browser upload (`RunLauncher` -> `POST /api/runs` -> `Control Room` -> `Live Bridge Chat` citations & refusal check) plus standalone `runnable_agent` execution | ✓ |
| Option 2 | Execute via FastAPI `POST /api/runs` script only and defer browser verification to Phase 11 | |

**User's choice:** Option 1.

---

## 4. Failure/Timeout Testing & Evidence Preservation

| Option | Description | Selected |
|--------|-------------|----------|
| Option 1 | Verify timeouts, 429 rate limits, `UNVERIFIED` judge verdicts, and optimizer rollback in fast offline tests, and preserve all live `artifacts/runs/<run_id>/` evidence (including failed runs) | ✓ |
| Option 2 | Delete failed run directories after logging error summaries | |

**User's choice:** Option 1.

---

## Agent's Discretion

- Exact timestamped `run_id` naming convention for the live Phase 10 College Placement acceptance run.
- Exact offline test structure separating evaluation integrity assertions from `@pytest.mark.live_llm` / `@pytest.mark.browser_e2e` suites.

## Deferred Ideas

- Phase 11 ChatGPT-style conversational UI & interactive clarification dialogue (`UI-01..05`).
- Phase 12 durable SQLite persistence & cloud deployment hardening (`DEPLOY-01..04`).
