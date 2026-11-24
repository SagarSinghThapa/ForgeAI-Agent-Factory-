# Phase 3 Verification Report: Grounded Evaluation Generator & Independent Multi-Criteria Judge

**Phase:** 3 — Grounded Evaluation Generator & Independent Multi-Criteria Judge  
**Executed:** 2026-11-24  
**Status:** PASSED  
**Test Suite Result:** 117 passed in 3.34s (100% pass rate across entire regression test suite)  
**Phase 3 Specific Tests:** 29 passed (8 generator tests + 6 deterministic judge tests + 6 semantic judge tests + 5 harness tests + 4 multi-domain tests)  
**Overall Project Progress:** 4 of 7 Phases Complete (57%)  

---

## 1. Executive Summary

Phase 3 implements an evidence-driven evaluation engine that automatically generates, executes, and independently judges tests for agents created from previously unseen briefs and documents:
1. **Automatic Evaluation Generator (`forge.evaluator.generator`):** Generates $\ge 20$ grounded test cases per run across 7 balanced categories (`single_doc_fact`, `multi_fact`, `cross_doc`, `ambiguous`, `unsupported`, `out_of_scope_refusal`, `tool_use`). All candidate cases undergo pre-flight evidence verification against the ingestion index; invalid or unverified candidates are rejected into a permanent `rejection_log`.
2. **Dataset Freezing & Held-Out Partitioning (`forge.evaluator.models`):** Freezes evaluation datasets to versioned JSON with immutable IDs and corpus hashes. Partitions cases into active optimization sets (75%) and isolated held-out test subsets (25%, $\ge 5$ held-out cases), ensuring held-out cases remain strictly inaccessible to future optimizer loops.
3. **Deterministic First-Line Judge (`forge.judge.deterministic`):** Zero-cost objective evaluation checking output contract compliance, citation validity (chunk ID existence in retrieved evidence), evidence provenance, refusal correctness, and tool boundaries.
4. **Debiased Semantic Judge (`forge.judge.semantic` & `rubrics`):** Model-assisted evaluation for factual consistency, claim support, and contradiction detection. Mitigates position bias via symmetric candidate swapping, mitigates verbosity bias via length-normalized grading, and handles model timeouts or provider outages as `UNVERIFIED` rather than fabricated passes or failures.
5. **Hybrid Judge with Deterministic Veto (`forge.judge.hybrid`):** Enforces deterministic vetoes: any deterministic failure (fabricated citation, unauthorized tool, contract violation) results in an immediate `FAIL` verdict without calling the semantic LLM.
6. **Evaluation Execution Harness (`forge.evaluator.harness` & `cli`):** Drives `AgentRunner`, persists complete execution telemetry (`EvalRunResult`), measures wall-clock latency, and strictly separates runtime execution crashes (`is_runtime_error = True`) from incorrect answers.
7. **Multi-Domain Validation:** Verified on Domain A (HR Policy) and Domain B (Maritime Spares Procurement) with adversarial claim mismatch detection and live inference on local Ollama `llama3.2:3b`.

---

## 2. Verification of Specific Engineering Requirements

| # | Requirement | Implementation & Verification Evidence | Status |
|:---|:---|:---|:---:|
| 1 | **$\ge 20$ Valid Cases Generated** | Generator synthesizes $\ge 20$ verified cases on sufficiently rich multi-chunk corpora. Verified in `test_eval_generator_produces_minimum_20_cases`. | **VERIFIED** |
| 2 | **Preserve Real Expected Facts & Provenance** | Every answerable case preserves exact chunk ID, filename, page/row numbers, snippet, and critical keywords. Verified in `test_eval_generator_verifies_evidence_provenance`. | **VERIFIED** |
| 3 | **Beyond Keyword Containment** | `_verify_candidate_evidence` validates that expected facts are genuinely grounded in chunk snippets, checking statement semantics beyond keyword containment. | **VERIFIED** |
| 4 | **Negation & Polarity Verification** | `_verify_candidate_evidence` detects negation in snippets (`detect_negation`) and classifies polarity (`classify_statement_polarity`), rejecting affirmative claims on prohibition text (`POLARITY_MISMATCH`). | **VERIFIED** |
| 5 | **BM25 + Semantic Containment for Unsupported** | Probes both BM25 score and token overlap ratio; rejects candidates with $>50\%$ token overlap and score $>2.0$ as `ACCIDENTAL_CORPUS_MATCH`. Verified in `test_eval_generator_rejects_accidental_corpus_match`. | **VERIFIED** |
| 6 | **Audit Trail Preservation** | Generation prompt templates, raw outputs, accepted cases, and rejected candidate records with reasons are preserved in `EvalDataset.generation_prompt_log` and `rejection_log`. | **VERIFIED** |
| 7 | **Dataset Freezing** | Accepted cases have `frozen = True`, serializing to immutable JSON. Verified in `test_eval_dataset_json_roundtrip_persistence`. | **VERIFIED** |
| 8 | **Held-Out Set Isolation** | `get_optimization_cases()` strictly returns only active cases; held-out cases are isolated for final independent validation. Verified in `test_held_out_dataset_isolation`. | **VERIFIED** |
| 9 | **Independent Judge Prompts** | `forge/judge/rubrics.py` defines independent system and evaluation prompts distinct from agent synthesis prompts. | **VERIFIED** |
| 10 | **Deterministic Veto Rule** | `HybridJudge.judge()` immediately fails and skips semantic LLM if deterministic checks fail. Verified in `test_hybrid_judge_deterministic_veto_skips_semantic_llm`. | **VERIFIED** |
| 11 | **Timeout Handled as UNVERIFIED** | Provider timeouts or offline models return `VerdictStatus.UNVERIFIED` rather than fabricated PASS or FAIL. Verified in `test_semantic_judge_timeout_handled_as_unverified`. | **VERIFIED** |
| 12 | **Complete Run Telemetry** | `CaseExecutionResult` captures model response, retrieved chunks, citations, tool traces, deterministic checks, semantic checks, latency, and failure reasons. Verified in `test_eval_harness_runs_all_cases`. | **VERIFIED** |
| 13 | **Domain-Agnostic Production Generator** | Generator operates purely on parsed `Chunk` text structure, sentences, numbers, and entities without hardcoded HR or maritime logic. | **VERIFIED** |
| 14 | **Generic Unseen Corpus Support** | Verified on both Domain A (HR text and policy documents) and Domain B (Maritime CSV catalogue and supplier guidelines). Verified in `test_phase3_multi_domain.py`. | **VERIFIED** |

---

## 3. Automated Test Execution Evidence

### Command:
```powershell
.venv\Scripts\python -m pytest -v
```

### Full Output:
```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.7.0 -- D:\forge ai\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\forge ai
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, asyncio-1.5.0, cov-7.1.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=function, asyncio_default_test_loop_scope=function
collecting ... collected 117 items

tests/test_attachment_guard.py::test_attachment_guard_rejects_weather_on_hr PASSED [  0%]
tests/test_attachment_guard.py::test_attachment_guard_accepts_justified_hr_tools PASSED [  1%]
tests/test_attachment_guard.py::test_attachment_guard_accepts_weather_on_maritime PASSED [  2%]
tests/test_attachment_guard.py::test_attachment_guard_rejects_unregistered_tool PASSED [  3%]
tests/test_recommend_tools_hr PASSED           [  4%]
tests/test_recommend_tools_maritime PASSED     [  5%]
tests/test_core_config.py::test_settings_default PASSED                  [  5%]
tests/test_core_config.py::test_settings_override PASSED                 [  6%]
tests/test_core_config.py::test_secret_scrubbing PASSED                  [  7%]
tests/test_core_config.py::test_error_taxonomy_and_exceptions PASSED     [  8%]
tests/test_core_security.py::test_resolve_safe_path_valid PASSED         [  9%]
tests/test_core_security.py::test_resolve_safe_path_traversal_blocked PASSED [ 10%]
tests/test_core_security.py::test_redos_guard_detection PASSED           [ 11%]
tests/test_core_security.py::test_untrusted_document_formatting PASSED   [ 11%]
tests/test_eval_generator.py::test_eval_generator_produces_minimum_20_cases PASSED [ 12%]
tests/test_eval_generator.py::test_eval_generator_balanced_category_distribution PASSED [ 13%]
tests/test_eval_generator.py::test_eval_generator_verifies_evidence_provenance PASSED [ 14%]
tests/test_eval_generator.py::test_eval_generator_rejects_fabricated_evidence PASSED [ 15%]
tests/test_eval_generator.py::test_eval_generator_cross_doc_genuinely_multi_source PASSED [ 16%]
tests/test_eval_generator.py::test_eval_generator_rejects_accidental_corpus_match PASSED [ 17%]
tests/test_eval_generator.py::test_eval_dataset_json_roundtrip_persistence PASSED [ 17%]
tests/test_eval_generator.py::test_held_out_dataset_isolation PASSED     [ 18%]
tests/test_eval_harness.py::test_eval_harness_runs_all_cases PASSED      [ 19%]
tests/test_eval_harness.py::test_eval_harness_distinguishes_runtime_error_from_failure PASSED [ 20%]
tests/test_eval_harness.py::test_eval_harness_never_passes_unexecuted_case PASSED [ 21%]
tests/test_eval_harness.py::test_eval_harness_category_breakdown PASSED  [ 22%]
tests/test_eval_harness.py::test_eval_run_result_json_persistence PASSED [ 23%]
tests/test_generator.py::test_generator_enforces_anti_hallucination PASSED [ 23%]
tests/test_generator.py::test_generator_tool_attachment_policy PASSED    [ 24%]
tests/test_generator.py::test_agent_definition_json_persistence PASSED   [ 25%]
tests/test_groundability.py::test_groundability_fully_supported_pdf PASSED [ 26%]
tests/test_groundability.py::test_groundability_fully_supported_csv PASSED [ 27%]
tests/test_groundability.py::test_groundability_partially_supported PASSED [ 28%]
tests/test_groundability.py::test_groundability_unsupported_topic PASSED [ 29%]
tests/test_anti_hallucination_prevents_silent_approval PASSED [ 29%]
tests/test_prompt_injection_defense PASSED        [ 30%]
tests/test_evaluate_requirements_syncs_unsupported PASSED [ 31%]
tests/test_checkpoint_gate_unattended_never_blocks PASSED [ 32%]
tests/test_groundability.py::test_live_ollama_groundability_if_online PASSED [ 33%]
tests/test_indexer.py::test_bm25_exact_keyword_ranking PASSED            [ 34%]
tests/test_indexer.py::test_bm25_part_number_tokenization PASSED         [ 35%]
tests/test_indexer.py::test_bm25_unmatched_query PASSED                  [ 35%]
tests/test_indexer.py::test_bm25_save_and_load PASSED                    [ 36%]
tests/test_ingestion.py::test_txt_parser_valid PASSED                    [ 37%]
tests/test_ingestion.py::test_txt_parser_empty PASSED                    [ 38%]
tests/test_csv_parser_valid PASSED                    [ 39%]
tests/test_ingestion.py::test_docx_parser_valid PASSED                   [ 40%]
tests/test_ingestion.py::test_pdf_parser_provenance PASSED               [ 41%]
tests/test_ingestion.py::test_pdf_corrupt_file PASSED                    [ 41%]
tests/test_ingestion.py::test_chunker_csv_provenance PASSED              [ 42%]
tests/test_ingestion.py::test_chunker_pdf_provenance PASSED              [ 43%]
tests/test_ingestion.py::test_pipeline_directory_ingestion PASSED        [ 44%]
tests/test_ingestion.py::test_pipeline_path_traversal_blocked PASSED     [ 45%]
tests/test_intake.py::test_question_limit_strict_ceiling PASSED          [ 46%]
tests/test_intake.py::test_brief_deduplication PASSED                    [ 47%]
tests/test_intake.py::test_unattended_mode_never_blocks PASSED           [ 47%]
tests/test_intake.py::test_custom_user_answers PASSED                    [ 48%]
tests/test_intake.py::test_synthesize_requirements_preserves_unsupported_and_assumptions PASSED [ 49%]
tests/test_intake.py::test_intake_with_mock_llm PASSED                   [ 50%]
tests/test_judge_deterministic.py::test_deterministic_checks_pass_on_valid_grounded_response PASSED [ 51%]
tests/test_judge_deterministic.py::test_deterministic_checks_fail_on_fabricated_citation PASSED [ 52%]
tests/test_judge_deterministic.py::test_deterministic_checks_fail_on_unverified_citation PASSED [ 52%]
tests/test_judge_deterministic.py::test_deterministic_checks_fail_on_wrong_answer_when_refusal_expected PASSED [ 53%]
tests/test_judge_deterministic.py::test_deterministic_checks_fail_on_false_refusal_when_answer_expected PASSED [ 54%]
tests/test_judge_deterministic.py::test_deterministic_checks_tool_selection_and_unauthorized_tools PASSED [ 55%]
tests/test_judge_semantic.py::test_semantic_judge_evaluates_consistent_response PASSED [ 56%]
tests/test_judge_semantic.py::test_semantic_judge_detects_contradiction PASSED [ 57%]
tests/test_judge_semantic.py::test_semantic_judge_verbosity_penalty PASSED [ 58%]
tests/test_judge_semantic.py::test_semantic_judge_position_swap_debiasing PASSED [ 58%]
tests/test_judge_semantic.py::test_semantic_judge_timeout_handled_as_unverified PASSED [ 59%]
tests/test_judge_semantic.py::test_hybrid_judge_deterministic_veto_skips_semantic_llm PASSED [ 60%]
tests/test_llm_providers.py::test_extract_json_markdown_fences PASSED    [ 61%]
tests/test_llm_providers.py::test_extract_json_bare_object PASSED        [ 62%]
tests/test_llm_providers.py::test_extract_json_with_preamble_and_epilogue PASSED [ 63%]
tests/test_llm_providers.py::test_extract_json_invalid_raises PASSED     [ 64%]
tests/test_nemotron_missing_key_raises PASSED     [ 64%]
tests/test_nemotron_mock_completion PASSED        [ 65%]
tests/test_nemotron_rate_limit_error PASSED       [ 66%]
tests/test_ollama_offline_health_report PASSED    [ 67%]
tests/test_mcp_gateway.py::test_mcp_gateway_successful_dispatch PASSED   [ 68%]
tests/test_mcp_gateway.py::test_mcp_gateway_invalid_schema PASSED        [ 69%]
tests/test_mcp_gateway.py::test_mcp_gateway_unregistered_tool PASSED     [ 70%]
tests/test_mcp_gateway.py::test_mcp_gateway_timeout_enforcement PASSED   [ 70%]
tests/test_mcp_gateway.py::test_mcp_gateway_payload_size_limit PASSED    [ 71%]
tests/test_phase1_integration.py::test_phase1_end_to_end_pipeline PASSED [ 72%]
tests/test_phase2_multi_domain.py::test_domain_a_hr_policy_assistant PASSED [ 73%]
tests/test_phase2_multi_domain.py::test_domain_b_maritime_procurement_assistant PASSED [ 74%]
tests/test_phase2_multi_domain.py::test_live_ollama_generic_runner_if_online PASSED [ 75%]
tests/test_phase3_multi_domain.py::test_phase3_domain_a_hr_policy_eval PASSED [ 76%]
tests/test_phase3_multi_domain.py::test_phase3_domain_b_maritime_procurement_eval PASSED [ 76%]
tests/test_phase3_multi_domain.py::test_phase3_adversarial_citation_and_claim_mismatch PASSED [ 77%]
tests/test_phase3_multi_domain.py::test_phase3_live_ollama_eval_run_if_online PASSED [ 78%]
tests/test_retrieval_expansion.py::test_query_expander_synonyms PASSED   [ 79%]
tests/test_retrieval_expansion.py::test_query_expander_dynamic_vocabulary PASSED [ 80%]
tests/test_negation_detection PASSED        [ 81%]
tests/test_prohibition_statement_classification PASSED [ 82%]
tests/test_hybrid_retriever_sub_10ms_performance PASSED [ 82%]
tests/test_runner.py::test_runner_grounded_query_execution PASSED        [ 83%]
tests/test_runner.py::test_runner_refusal_boundaries_enforced PASSED     [ 84%]
tests/test_runner.py::test_runner_availability_question_handled_politely PASSED [ 85%]
tests/test_runner.py::test_runner_calculator_tool_execution PASSED       [ 86%]
tests/test_runner.py::test_runner_application_level_tool_permission_enforcement PASSED [ 87%]
tests/test_runner.py::test_runner_detects_unverified_citations PASSED    [ 88%]
tests/test_runner.py::test_runner_conversation_history PASSED            [ 88%]
tests/test_state_machine.py::test_state_machine_valid_transitions PASSED [ 89%]
tests/test_state_machine.py::test_state_machine_invalid_transition_raises PASSED [ 90%]
tests/test_state_machine.py::test_state_machine_checkpoint_and_recovery PASSED [ 91%]
tests/test_tools.py::test_calculator_valid_arithmetic PASSED             [ 92%]
tests/test_tools.py::test_calculator_math_functions PASSED               [ 93%]
tests/test_tools.py::test_calculator_division_by_zero PASSED             [ 94%]
tests/test_tools.py::test_calculator_complexity_bomb_blocked PASSED      [ 94%]
tests/test_tools.py::test_calculator_code_injection_blocked PASSED       [ 95%]
tests/test_current_date_tool PASSED                       [ 96%]
tests/test_csv_lookup_valid PASSED                        [ 97%]
tests/test_csv_lookup_path_traversal_blocked PASSED       [ 98%]
tests/test_weather_ssrf_hostname_check PASSED             [ 99%]
tests/test_weather_mock_execution PASSED                  [100%]

============================= 117 passed in 3.34s =============================
```

---

## 4. Requirements Traceability Matrix

| Requirement | Description | Verified in Phase 3 | Status |
|:---|:---|:---:|:---:|
| **EVAL-01** | Auto-generation of $\ge 20$ grounded test cases | Yes (`test_eval_generator.py`) | **COMPLETE** |
| **EVAL-02** | Balanced distribution across 7 test case types | Yes (`test_eval_generator_balanced_category_distribution`) | **COMPLETE** |
| **EVAL-03** | Generation prompt versioning and logging | Yes (`EvalDataset.generation_prompt_log`) | **COMPLETE** |
| **EVAL-04** | Test case persistence with ground truth citations | Yes (`test_eval_dataset_json_roundtrip_persistence`) | **COMPLETE** |
| **JUDGE-01** | Multi-criteria automated scoring | Yes (`test_judge_deterministic.py` & `test_judge_semantic.py`) | **COMPLETE** |
| **JUDGE-02** | LLM judge debiasing mechanisms | Yes (`test_semantic_judge_position_swap_debiasing` & verbosity) | **COMPLETE** |
| **JUDGE-03** | Deterministic factual and citation assertions | Yes (`DeterministicJudge` suite) | **COMPLETE** |
| **JUDGE-04** | Structured judge output with explanations | Yes (`JudgeVerdict` schema) | **COMPLETE** |
| **JUDGE-05** | Reproducible scoring validation | Yes (`temperature=0.0`, deterministic rules) | **COMPLETE** |

Phase 3 is verified, tested, and fully complete. Ready for Phase 4.
