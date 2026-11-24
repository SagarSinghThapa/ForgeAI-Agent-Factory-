# Plan 04-01 Summary: Failure Classifier and Diagnostic Taxonomy

**Status:** Completed  
**Timestamp:** 2026-11-24  
**Requirements Covered:** OPT-01  

## Overview
Implemented the Failure Classifier and diagnostic taxonomy module (`forge/optimizer/`).
The classifier ingests evaluation verdicts, deterministic check results, and execution traces, categorizing failures into OceanAI's four mandatory failure categories: `retrieval_miss`, `prompt_defect`, `hallucination`, and `wrong_refusal`, alongside `unverified` states.

## Deliverables
1. **`forge/optimizer/models.py`:**
   - `FailureCategory`: `RETRIEVAL_MISS`, `PROMPT_DEFECT`, `HALLUCINATION`, `WRONG_REFUSAL`, `UNVERIFIED`.
   - `FailureSubcategory`: `TOOL_DEFECT`, `CITATION_ERROR`, `CONTRACT_VIOLATION`, `FALSE_REFUSAL`, `FALSE_ACCEPTANCE`, `MISSING_FACTS`, `CONTRADICTION`, `JUDGE_UNAVAILABLE`.
   - `DiagnosticRecord`: Detailed autopsy capturing category, subcategory, confidence, uncertainty flag, reasoning, evidence snippets, and recommended action.
   - `DiagnosisSummary`: Run-level aggregation with category/subcategory frequency distributions and primary bottleneck identification.
2. **`forge/optimizer/classifier.py`:**
   - `FailureClassifier`:
     - Distinguishes wrong refusals (false refusals vs false acceptances).
     - Identifies contract violations and tool selection defects.
     - Detects citation errors (non-existent chunk IDs) and hallucinations (contradictions, low claim support, failed provenance).
     - Arbitrates between `retrieval_miss` and `prompt_defect` using critical keyword coverage across retrieved context chunks (default threshold 50%).
     - Preserves uncertainty and judge timeouts (`confidence=0.0`, `uncertainty_flag=True`) without fabricating certainty.
3. **`tests/test_failure_classifier.py`:**
   - 11 comprehensive unit tests covering all categories, subcategories, boundary conditions, and run-level aggregation.

## Verification
- `pytest tests/test_failure_classifier.py` passed with 11/11 tests.
- Full regression suite passed with 128 tests in 3.66s.
