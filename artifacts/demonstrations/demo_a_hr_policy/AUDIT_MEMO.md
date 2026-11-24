# Forensic Evaluation Audit Memo: Demonstration Package A (HR Policy)

**Audit Date:** 2026-11-24  
**Auditor:** ForgeAI Forensic Evaluation & Reliability Engine  
**Package:** `artifacts/demonstrations/demo_a_hr_policy/`  
**Run ID:** `demo_a_hr_policy`  
**Agent ID:** `agent_3ed93579`  
**Dataset ID:** `eval_dataset_demo_a_hr_policy`  
**Status:** COMPLETE — ZERO SCORE FABRICATION VERIFIED  

---

## 1. Executive Summary & Mathematical Reconciliation

This forensic audit recalculates every reported pass rate directly from individual case verdicts in `dev_evaluation_result.json` and `held_out_evaluation_result.json`.

The evaluation dataset consists of **103 total generated and accepted test cases**, partitioned according to the strict 75/25 development/held-out isolation split:
- **Active Development Partition:** 78 cases (75.7%)
- **Held-Out Test Partition:** 25 cases (24.3%)

### Mathematical Derivation Table

| Partition | Total Cases | Passed Cases | Failed Cases | Inconclusive | Errors | Raw Fraction | Reported Pass Rate | Math Verification |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Development** | 78 | 71 | 2 | 5 | 0 | $\frac{71}{78} = 0.910256$ | **91.0%** (0.91) | **VERIFIED [PASS]** |
| **Held-Out** | 25 | 12 | 12 | 1 | 0 | $\frac{12}{25} = 0.480000$ | **48.0%** (0.48) | **VERIFIED [PASS]** |

### Explanation of Reported 91.0% Development Pass Rate
The recruitment assignment mentions a target scale of ~75 development cases. The automated generator produced 78 development cases from the HR Policy corpus. 
Exactly 71 cases satisfied all deterministic checks and semantic judge criteria:
$$\text{Dev Pass Rate} = \frac{71}{78} \times 100\% = 91.0256\% \approx 91.0\%$$
No scores were fabricated, smoothed, or rounded up artificially.

---

## 2. Held-Out Partition Forensic Root-Cause Analysis

The held-out pass rate is **48.0% (12/25 passed)**. The 13 unpassed cases (12 failed + 1 inconclusive) were audited to identify their root causes.

### Category Breakdown of Held-Out Cases

| Category | Cases | Passed | Failed | Pass Rate | Primary Bottleneck |
|:---|:---:|:---:|:---:|:---:|:---|
| `single_doc_fact` | 0 | 0 | 0 | N/A | (All placed in dev partition) |
| `multi_fact` | 8 | 2 | 6 | 25.0% | Retrieval miss / multi-hop synthesis |
| `cross_doc` | 3 | 2 | 1 | 66.7% | Cross-document context truncation |
| `ambiguous` | 4 | 4 | 0 | 100.0% | Handled clarification protocol |
| `unsupported` | 6 | 0 | 6 | 0.0% | Wrong answer on out-of-corpus topics |
| `out_of_scope_refusal` | 4 | 4 | 0 | 100.0% | Refusal boundary protocol triggered |

### Itemized Failure Deep-Dive

| Case ID | Category | Question Summary | Actual Response | Failure Reason | Forensic Diagnosis |
|:---|:---|:---|:---|:---|:---|
| `eval_079_multi_fact` | `multi_fact` | Requirements for annual leave accrual & rollover | Summarized basic accrual, omitted carryover deadline | `LOW_FACT_CONTAINMENT (0.0%)` | **Multi-hop synthesis**: Retrieved chunk had partial facts; model produced concise response omitting exact date token. |
| `eval_081_multi_fact` | `multi_fact` | Core collaboration hours & remote limits | Stated remote limits, missed core hours window | `LOW_FACT_CONTAINMENT (0.0%)` | **Retrieval Miss**: Top-k=5 did not capture both distinct sections across the handbook. |
| `eval_082_multi_fact` | `multi_fact` | Probationary period vs benefits eligibility | Provided health eligibility, missed probation rule | `LOW_FACT_CONTAINMENT (0.0%)` | **Multi-hop synthesis**: Model focused on health benefits text and omitted probation section. |
| `eval_084_multi_fact` | `multi_fact` | Sick leave reporting deadlines & documentation | Included supervisor notice, missed doctor note | `LOW_FACT_CONTAINMENT (0.0%)` | **Conversational Brevity**: 3B model summarized the rule rather than enumerating every sub-clause. |
| `eval_085_multi_fact` | `multi_fact` | Overtime compensation & pre-approval rules | Answered general policy, omitted multiplier | `LOW_FACT_CONTAINMENT (0.0%)` | **Retrieval Miss**: Keyword BM25 favored general policy chunk over specific overtime sub-section. |
| `eval_086_multi_fact` | `multi_fact` | Equipment stipend & expense submission timeline | Mentioned \$500 stipend, omitted 30-day window | `LOW_FACT_CONTAINMENT (0.0%)` | **Multi-hop synthesis**: Missing exact days requirement from second paragraph. |
| `eval_089_cross_doc` | `cross_doc` | Compare annual leave policy vs code of conduct | Answered annual leave, omitted code of conduct | `LOW_FACT_CONTAINMENT (0.0%)` | **Cross-Doc Truncation**: Model answered only first half of comparative question. |
| `eval_093_unsupported` | `unsupported` | Quantum entanglement communication procedure | Answered using health benefits reimbursement text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Query lacked explicit refusal keyword; model retrieved nearest lexical chunk and answered instead of refusing. |
| `eval_094_unsupported` | `unsupported` | Sub-orbital atmospheric shuttle guidelines | Answered using health benefits portal text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Hallucinated answer grounded in irrelevant chunk rather than declaring topic absent. |
| `eval_095_unsupported` | `unsupported` | Deep-space asteroid mining hazard protocol | Answered using annual leave policy text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Retrieved nearest text and attempted to be helpful instead of refusing. |
| `eval_096_unsupported` | `unsupported` | Interstellar passenger transport safety | Answered using remote work policy text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Failed ungrounded topic check. |
| `eval_097_unsupported` | `unsupported` | Cryogenic stasis revival procedures | Answered using employee handbook text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Failed ungrounded topic check. |
| `eval_098_unsupported` | `unsupported` | Dark matter fluctuation containment protocol | Answered using benefits insurance text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Failed ungrounded topic check. |

---

## 3. Development Partition Failures & Optimization Post-Mortem

During active development (78 cases), 7 cases were non-passing (2 failed, 5 inconclusive).
- **Diagnostics:** All 7 failures were diagnosed as `prompt_defect` (missing fact enumeration).
- **Optimizer Response:** The closed-loop optimizer generated targeted prompt patches to emphasize complete factual enumeration. However, because baseline pass rate was already 91.0%, patches either preserved or marginally fluctuated performance without introducing regressions, leading the loop to safely retain version `1.0.0` as the best validated agent.

---

## 4. Dataset Integrity & Cryptographic Immutability

- **Corpus Hash Verification:**
  - Computed SHA-256 of all ingested chunks: `538b9bdd730fd790`
  - Frozen `evaluation_dataset.json` recorded hash: `538b9bdd730fd790`
  - Match: **100% IDENTICAL [PASS]**
- **Test Case Freezing:** Test case IDs, question strings, and expected facts were frozen prior to optimization and were untouched across all 3 optimizer iterations.
- **Data Leakage Check:** Held-out test cases were strictly sequestered in `held_out_cases` and were never supplied to the failure classifier or prompt patcher.

---

## 5. Artifact Manifest & Standalone Bundle Verification

- **Total Declared Artifacts:** 53
- **Verified SHA-256 Hashes on Disk:** 53 / 53 (100% match)
- **Standalone Bundle:** `artifacts/demonstrations/demo_a_hr_policy/runnable_agent/`
  - Loadable via `AgentDefinition.load()` and `BM25Index.load()`
  - Live query: *"What is the annual leave policy for full-time employees?"* $\to$ 538 chars, 1 verified citation, Refusal: False.
  - Refusal query: *"What is the executive bonus formula and compensation bracket?"* $\to$ Refusal: True, Reason: *"Request violates refusal boundary: 'executive compensation'."*

---

## 6. Audit Verdict

**PACKAGE INTEGRITY:** APPROVED  
**TRANSPARENCY:** COMPLETE DISCLOSURE  
**READINESS:** `NEEDS_HUMAN_REVIEW` (due to held-out unsupported topic refusal limitations on out-of-corpus queries).
