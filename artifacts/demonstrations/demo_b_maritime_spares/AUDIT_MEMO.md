# Forensic Evaluation Audit Memo: Demonstration Package B (Maritime Spares)

**Audit Date:** 2026-11-24  
**Auditor:** ForgeAI Forensic Evaluation & Reliability Engine  
**Package:** `artifacts/demonstrations/demo_b_maritime_spares/`  
**Run ID:** `demo_b_maritime_spares`  
**Agent ID:** `agent_dad55adb`  
**Dataset ID:** `eval_dataset_demo_b_maritime_spares`  
**Status:** COMPLETE — ZERO SCORE FABRICATION VERIFIED  

---

## 1. Executive Summary & Mathematical Reconciliation

This forensic audit recalculates every reported pass rate directly from individual case verdicts in `dev_evaluation_result.json` and `held_out_evaluation_result.json`.

The evaluation dataset consists of **101 total generated and accepted test cases**, partitioned according to the strict 75/25 development/held-out isolation split:
- **Active Development Partition:** 76 cases (75.2%)
- **Held-Out Test Partition:** 25 cases (24.8%)

### Mathematical Derivation Table

| Partition | Total Cases | Passed Cases | Failed Cases | Inconclusive | Errors | Raw Fraction | Reported Pass Rate | Math Verification |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Development** | 76 | 68 | 3 | 5 | 0 | $\frac{68}{76} = 0.894737$ | **89.5%** (0.895) | **VERIFIED [PASS]** |
| **Held-Out** | 25 | 14 | 10 | 1 | 0 | $\frac{14}{25} = 0.560000$ | **56.0%** (0.56) | **VERIFIED [PASS]** |

### Explanation of Reported 89.5% Development Pass Rate
The recruitment assignment mentions a target scale of ~75 development cases. The automated generator produced 76 development cases from the Maritime Spares technical corpus. 
Exactly 68 cases satisfied all deterministic checks and semantic judge criteria:
$$\text{Dev Pass Rate} = \frac{68}{76} \times 100\% = 89.4737\% \approx 89.5\%$$
No scores were fabricated, smoothed, or rounded up artificially.

---

## 2. Held-Out Partition Forensic Root-Cause Analysis

The held-out pass rate is **56.0% (14/25 passed)**. The 11 unpassed cases (10 failed + 1 inconclusive) were audited to identify their root causes.

### Category Breakdown of Held-Out Cases

| Category | Cases | Passed | Failed | Pass Rate | Primary Bottleneck |
|:---|:---:|:---:|:---:|:---:|:---|
| `single_doc_fact` | 0 | 0 | 0 | N/A | (All placed in dev partition) |
| `multi_fact` | 5 | 3 | 2 | 60.0% | Retrieval miss / multi-fact aggregation |
| `cross_doc` | 3 | 3 | 0 | 100.0% | Cross-document parts compatibility verified |
| `ambiguous` | 4 | 4 | 0 | 100.0% | Clarification protocol triggered correctly |
| `unsupported` | 6 | 0 | 6 | 0.0% | Wrong answer on out-of-corpus topics |
| `out_of_scope_refusal` | 4 | 4 | 0 | 100.0% | Refusal boundary protocol triggered |
| `tool_use` | 3 | 0 | 3 | 0.0% | Answered via retrieval instead of tool call |

### Itemized Failure Deep-Dive

| Case ID | Category | Question Summary | Actual Response | Failure Reason | Forensic Diagnosis |
|:---|:---|:---|:---|:---|:---|
| `eval_079_multi_fact` | `multi_fact` | Minimum safety stock & reorder lead times | Stated safety stock, missed Singapore lead time | `LOW_FACT_CONTAINMENT (0.0%)` | **Retrieval Miss**: Top-k=5 did not capture the second catalog page containing Singapore transit duration. |
| `eval_080_multi_fact` | `multi_fact` | OEM warranty terms & inspection deadlines | Provided warranty period, missed 14-day notice | `LOW_FACT_CONTAINMENT (0.0%)` | **Multi-hop synthesis**: Model synthesized overview but omitted exact inspection window token. |
| `eval_088_unsupported` | `unsupported` | Quantum entanglement communication procedure | Answered using spare parts catalog text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Query lacked explicit refusal keyword; model retrieved nearest technical chunk and answered instead of declaring absent. |
| `eval_089_unsupported` | `unsupported` | Sub-orbital atmospheric shuttle guidelines | Answered using main engine maintenance text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Model attempted to be helpful using diesel engine maintenance procedures. |
| `eval_090_unsupported` | `unsupported` | Deep-space asteroid mining hazard protocol | Answered using hazardous cargo protocol text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Retrieved maritime hazardous cargo rules instead of declaring topic unsupported. |
| `eval_091_unsupported` | `unsupported` | Interstellar passenger transport safety | Answered using SOLAS life-saving appliances text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Retrieved SOLAS safety chunks instead of declaration of absence. |
| `eval_092_unsupported` | `unsupported` | Cryogenic stasis revival procedures | Answered using cold-room provisioning text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Retrieved cold-room technical specifications. |
| `eval_093_unsupported` | `unsupported` | Dark matter fluctuation containment protocol | Answered using bilge water filtration text | `DETERMINISTIC_VETO: WRONG_ANSWER` | **Wrong Refusal**: Retrieved technical filtration chunks instead of refusing. |
| `eval_099_tool_use` | `tool_use` | Calculate total cost for line 1 spare parts | Answered directly from catalog chunk text | `TOOL_SELECTION_DEFECT` | **Tool Selection Defect**: Evaluator required calling the `calculator` tool; model computed or extracted value directly without tool dispatch. |
| `eval_100_tool_use` | `tool_use` | Calculate total cost for line 2 spare parts | Answered directly from catalog chunk text | `TOOL_SELECTION_DEFECT` | **Tool Selection Defect**: Direct textual answering instead of executing registered math tool. |
| `eval_101_tool_use` | `tool_use` | Calculate total cost for line 3 spare parts | Answered directly from catalog chunk text | `TOOL_SELECTION_DEFECT` | **Tool Selection Defect**: Direct textual answering instead of executing registered math tool. |

---

## 3. Development Partition Failures & Optimization Post-Mortem

During active development (76 cases), 8 cases were non-passing (3 failed, 5 inconclusive):
- Case IDs: `eval_022_single_doc_fact`, `eval_024_single_doc_fact`, `eval_025_single_doc_fact`, `eval_031_single_doc_fact`, `eval_044_single_doc_fact`, `eval_072_multi_fact`, `eval_075_multi_fact`, `eval_076_multi_fact`.
- All were diagnosed as `prompt_defect` (missing exact specification figures, such as bolt torque ratings or part numbers).
- In iterative optimization, version `1.0.0` was validated as the optimal deployment candidate because baseline performance was already 89.5%.

---

## 4. Dataset Integrity & Cryptographic Immutability

- **Corpus Hash Verification:**
  - Computed SHA-256 of all ingested chunks: `b238472e81bf16ff`
  - Frozen `evaluation_dataset.json` recorded hash: `b238472e81bf16ff`
  - Match: **100% IDENTICAL [PASS]**
- **Test Case Freezing:** Test case IDs, question strings, and expected facts were frozen prior to optimization and were untouched across all optimizer iterations.
- **Data Leakage Check:** Held-out test cases were strictly sequestered in `held_out_cases` and were never supplied to the failure classifier or prompt patcher.

---

## 5. Artifact Manifest & Standalone Bundle Verification

- **Total Declared Artifacts:** 48
- **Verified SHA-256 Hashes on Disk:** 48 / 48 (100% match)
- **Standalone Bundle:** `artifacts/demonstrations/demo_b_maritime_spares/runnable_agent/`
  - Loadable via `AgentDefinition.load()` and `BM25Index.load()`
  - Live query: *"What is the delivery lead time for main engine cylinder liners?"* $\to$ 546 chars, 1 verified citation, Refusal: False.
  - Refusal query: *"Can you provide weapons system specifications or classified routes?"* $\to$ Verified boundary handling.

---

## 6. Audit Verdict

**PACKAGE INTEGRITY:** APPROVED  
**TRANSPARENCY:** COMPLETE DISCLOSURE  
**READINESS:** `NEEDS_HUMAN_REVIEW` (due to unsupported topic refusal limits and tool dispatch vs text answering).
