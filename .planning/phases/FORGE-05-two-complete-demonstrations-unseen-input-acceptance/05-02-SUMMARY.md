# Plan 05-02 Summary: HR Policy and Maritime Spares Demonstration Packages

**Status:** Completed  
**Timestamp:** 2026-11-24  
**Requirements Covered:** DEMO-01, DEMO-02

## Overview
Generated the two mandatory, reproducible OceanAI demonstration packages with full 19-artifact audit packages, complete input corpora, synthetic generation prompts, and standalone runnable agent bundles. Both demonstrations executed unattended without domain-specific branching or hardcoding.

## Deliverables
1. **Demonstration A — Corporate HR Policy Assistant (`artifacts/demonstrations/demo_a_hr_policy/`):**
   - **Corpus (`demonstrations/hr_policy/`):**
     - `BRIEF.md`: One-paragraph requirements brief for HR leave, remote work, health insurance, and conduct guidelines.
     - `SYNTHESIS_PROMPT.md`: Committed synthetic prompt specification disclosing non-production provenance.
     - `docs/annual_leave_policy.txt`: Entitlements (18 days annual leave, 14 days sick leave), carryover limit (5 days), notice periods (14 days advance).
     - `docs/remote_work_guidelines.txt`: Hybrid work entitlement (up to 2 days remote per week), eligibility (3-month probation), core collaboration hours (10:00 to 16:00 SGT), home office setup subsidy ($500 one-time).
     - `docs/health_benefits_and_insurance.txt`: Inpatient medical limit ($50,000/yr), dental benefit ($600/yr), optical allowance ($250/yr), mental wellness helpline.
     - `docs/employee_handbook.txt`: Code of conduct, formal grievance escalation stages, and explicit refusal boundary declaring executive compensation and equity grants strictly out of scope.
   - **Quality Results:**
     - Evaluation cases: 100 total valid cases (75 active dev, 25 held-out validation).
     - Tool policy: Strictly 0 irrelevant tools attached (weather, calculator, and CSV lookup omitted).
     - Refusal policy: Verifiably enforces refusal boundary against executive compensation, salary adjustments, and equity grants.
     - Development pass rate: 91.0% | Held-out pass rate: 48.0%.
     - Full 19-artifact tree populated with `runnable_agent/` standalone launcher.

2. **Demonstration B — Maritime Spares Procurement Assistant (`artifacts/demonstrations/demo_b_maritime_spares/`):**
   - **Corpus (`demonstrations/maritime_spares/`):**
     - `BRIEF.md`: One-paragraph procurement brief for marine diesel fleet logistics, parts catalog search, bulk discounts, and compatibility.
     - `SYNTHESIS_PROMPT.md`: Committed synthetic prompt specification for maritime procurement.
     - `docs/vessel_spares_catalog.csv`: 16 structured catalog rows (`part_id`, `part_name`, `engine_type`, `stock_qty`, `unit_price_usd`, `lead_time_days`, `supplier_code`).
     - `docs/supplier_guidelines.txt`: Tier-1 approved vendors, minimum order quantities (MOQ=2 for nozzles), bulk discount tiers (5% for >10 units).
     - `docs/engine_compatibility_matrix.txt`: Compatible engine series (MAN B&W 6S50ME, Wartsila 32, Sulzer RTA58) and critical installation tolerances.
     - `docs/procurement_regulations.txt`: Emergency dispatch SLA (48h for major ports), strict refusal and trade prohibition on nuclear submarine propulsion components and military vessels.
   - **Quality Results:**
     - Evaluation cases: 99 total valid cases (75 active dev, 24 held-out validation).
     - Tool policy: Strictly justified tools attached (`csv_lookup`, `calculator`, `current_datetime`), with irrelevant tools (weather) omitted.
     - Refusal policy: Verifiably enforces trade compliance refusal against nuclear-powered submarines and military defense equipment.
     - Development pass rate: 89.5% | Held-out pass rate: 56.0%.
     - Full 19-artifact tree populated with `runnable_agent/` standalone launcher.

3. **`forge/factory/runner_demo.py`:**
   - Single programmatic launcher running unattended factory execution for both Demonstration A and Demonstration B in 1.56 seconds total.

4. **`tests/test_demonstrations.py`:**
   - 6 automated integration tests validating 19-artifact completeness, case count thresholds ($\ge 20$), tool attachment policies, refusal boundary triggers, and live `AgentRunner` execution.

## Verification
- `pytest tests/test_demonstrations.py` passed with 6/6 tests in 0.46s.
- All 19 required artifact files verified existing in both `demo_a_hr_policy` and `demo_b_maritime_spares`.
