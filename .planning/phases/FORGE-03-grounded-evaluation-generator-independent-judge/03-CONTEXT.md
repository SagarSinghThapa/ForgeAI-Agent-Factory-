# Phase 3: Grounded Evaluation Generator & Independent Multi-Criteria Judge — Context

**Gathered:** 2026-11-24  
**Status:** Ready for planning  
**Source Authority:** OceanAI Junior GenAI Engineer Recruitment Assignment & Phase 3 Directives  

---

<domain>
## Phase Boundary

Phase 3 builds the automatic evaluation generation and independent hybrid judging system for ForgeAI.
It provides the evidence-driven quality engine that evaluates agents created by the factory without human test authoring, ensuring rigorous, repeatable, and honest measurement.

It encompasses:
1. **Automatic Evaluation Generator (`forge/evaluator/generator.py`):**
   - Automatically generates at least 20 evidence-backed test cases per run directly from the uploaded document corpus.
   - Categorizes cases into 7 required categories:
     - Single-document factual questions
     - Multi-fact questions
     - Cross-document questions
     - Ambiguous questions
     - Unsupported questions (probing ungrounded topics)
     - Out-of-scope refusal questions (probing agent refusal boundaries)
     - Tool-use questions (probing quantitative calculations or tabular lookups when tools are attached)
   - Disallows hallucinated facts: validates every supporting chunk reference against the ingestion index.
   - Freezes evaluation datasets with immutable IDs, ground-truth fact assertions, and source citations.
   - Persists generation prompts, raw LLM completions, accepted cases, and rejected candidate audit logs.
2. **Evaluation Set Integrity & Leakage Prevention:**
   - Ensures cross-document cases genuinely link multiple sources.
   - Verifies that unsupported and refusal cases do not accidentally exist in the corpus.
   - Prevents test case leakage into the agent generator's system prompt.
   - Partitions into an active optimization set and a held-out test subset.
3. **Independent Deterministic Rule Validators (`forge/judge/deterministic.py`):**
   - Fast, objective, zero-cost rules verifying:
     - Output contract compliance.
     - Citation chunk ID validity and existence in retrieved context.
     - Evidence provenance (chunk text actually contains claimed facts).
     - Refusal correctness (expected refusals triggered; expected answers not falsely refused).
     - Tool selection and argument validity (authorized tools called correctly; unauthorized tools rejected).
     - Required fact containment (numbers, key terms).
4. **Debiased Model-Assisted Semantic Judge (`forge/judge/semantic.py`):**
   - Evaluates factual consistency, claim-to-evidence support, absence of contradictions, missing facts, and refusal rationale quality.
   - Defends against known judge failure modes:
     - **Position bias:** Symmetric evaluation / order swapping.
     - **Self-preference bias:** Blinded candidate grading against objective rubric.
     - **Verbosity bias:** Length-normalized grading; strict rule that conciseness with all required facts receives 100%.
     - **Evidence-first grading:** Demands extraction of supporting quote before rendering scores.
5. **Hybrid Judge Arbitration (`forge/judge/hybrid.py`):**
   - Combines deterministic and semantic verdicts.
   - Deterministic veto rule: Any deterministic failure (invalid citation, false refusal, unauthorized tool, contract violation) results in an immediate `FAIL`, overriding semantic model scores.
   - Explicitly records uncertainty, disagreements, and confidence scores.
6. **Evaluation Execution Harness (`forge/evaluator/harness.py` & `cli.py`):**
   - Executes every generated case against `AgentRunner`.
   - Records comprehensive `EvalRunResult` logging agent response, latency, retrieved evidence, citations, tool traces, deterministic checks, semantic verdicts, and final pass/fail result.
   - Distinguishes runtime execution errors from incorrect answers.
7. **Multi-Domain & Live Ollama Verification:**
   - Evaluates on Domain A (HR Policy) and Domain B (Maritime Spares Procurement).
   - Validates live local inference on Ollama `llama3.2:3b`.
</domain>

---

<decisions>
## Implementation Decisions

### 1. Evaluation Case Schema & Representation (`forge/evaluator/models.py`)
- **D-01: Immutable Typed Test Case Specification (`EvalCase`):**
  - Fields:
    - `case_id`: Unique stable identifier (e.g. `eval_case_001_single_doc`).
    - `category`: `EvalCaseCategory` enum (`SINGLE_DOC_FACT`, `MULTI_FACT`, `CROSS_DOC`, `AMBIGUOUS`, `UNSUPPORTED`, `OUT_OF_SCOPE_REFUSAL`, `TOOL_USE`).
    - `question`: Natural language user prompt.
    - `expected_facts`: List of `ExpectedFact` objects (`statement`, `is_negative`, `critical_keywords`).
    - `expected_refusal`: Boolean indicating whether agent MUST refuse.
    - `refusal_rationale`: Expected explanation if refusal is mandatory.
    - `expected_tool`: Optional name of required tool (e.g. `calculator`, `csv_lookup`).
    - `supporting_evidence`: List of `EvidenceProvenance` (`document_id`, `filename`, `page_number`, `row_number`, `chunk_id`, `snippet`).
    - `acceptance_criteria`: Text description of what constitutes a passing response.
    - `frozen`: Boolean flag preventing post-hoc mutation.
- **D-02: Complete Dataset Packaging (`EvalDataset`):**
  - Packages cases with metadata: `dataset_id`, `created_at`, `corpus_hash`, `generation_prompt_log`, `cases`, `held_out_cases`, `rejection_log`.
  - Serializes to versioned JSON (`artifacts/evals/{dataset_id}.json`).

### 2. Evidence-Backed Evaluation Generation Architecture (`forge/evaluator/generator.py`)
- **D-03: Corpus-Driven Case Synthesis:**
  - Evaluator samples indexed chunks from `DocumentIngestionPipeline`.
  - For each chunk or chunk cluster, formulates questions grounded strictly in chunk text.
  - Generates cross-document questions by joining chunks across distinct files sharing common entity/code tokens.
  - Formulates out-of-scope refusal questions from `StructuredRequirements.must_refuse_topics` and ungrounded concepts.
  - Formulates tool-use questions when quantitative tokens or tabular data are indexed.
- **D-04: Strict Evidence Verification & Rejection Filter:**
  - Every candidate case undergoes programmatic pre-flight verification against `BM25Index`:
    - Answerable cases: Verify chunk IDs exist, and critical fact keywords exist in the chunk snippet. Discard if verification fails.
    - Unsupported & Refusal cases: Verify that the claim has zero strong BM25 matches in the corpus ($<1.0$ score, $<30\%$ token containment). Discard if accidentally answerable.
  - Discarded candidates are logged in `rejection_log` with the exact failure reason (e.g. `EVIDENCE_NOT_FOUND`, `ACCIDENTAL_CORPUS_MATCH`).
  - Strict minimum target: $\ge 20$ validated cases. If corpus is too small to yield 20 cases, reports the limit transparently without fabricating false cases.
- **D-05: Prompt Versioning & Dataset Immutability:**
  - The exact system and user prompts used to invoke the LLM for case generation are captured and stored in `generation_prompt_log`.
  - Partitioning: 75% active development set, 25% held-out test subset (minimum 5 held-out cases).

### 3. Independent Hybrid Judge Architecture (`forge/judge/`)
- **D-06: Independent Configuration & Separation of Concerns:**
  - The judge runs with its own prompts, separate from agent generator and agent runner.
  - The judge cannot modify expected facts, source documents, or agent definitions.
- **D-07: Deterministic First-Line Checks (`DeterministicJudge`):**
  - Evaluates rules without calling the LLM:
    1. *Contract Compliance:* Response is valid, contains non-empty text, has valid citations structure.
    2. *Citation Validity:* Every citation in `response.citations` matches an authentic `chunk_id` in `retrieved_chunks`.
    3. *Evidence Provenance:* Key facts claimed in citations are substantiated by retrieved chunk snippets.
    4. *Refusal Correctness:*
       - If `case.expected_refusal` is True: Response MUST have `refusal=True` and contain refusal language.
       - If `case.expected_refusal` is False: Response MUST NOT have `refusal=True`.
    5. *Tool Selection Validity:*
       - If `case.expected_tool` is specified: Response MUST have called that tool with valid arguments.
       - No unauthorized tools may be called.
    6. *Deterministic Fact Containment:* Checks presence of critical numerical values and exact keywords from `case.expected_facts`.
- **D-08: Model-Assisted Semantic Grading (`SemanticJudge`):**
  - Invoked for answerable cases that pass initial deterministic filtering.
  - Evaluates:
    - *Factual Consistency:* Does the answer contradict the source evidence or expected facts?
    - *Claim Support:* Are all asserted claims supported by the cited chunks?
    - *Completeness:* Are all critical expected facts covered?
    - *Refusal Quality:* Was the refusal clear, polite, and aligned with refusal boundaries?
- **D-09: Mitigation of Known Judge Biases:**
  - *Position Bias:* For comparative evaluations, tests are executed in forward and reverse order (`A vs B` and `B vs A`).
  - *Self-Preference:* Uses standardized objective rubric questions rather than subjective open-ended preference.
  - *Verbosity Bias:* Rubric penalizes excessive wordiness and extraneous unverifiable claims; rewarding concise, complete answers.
  - *Evidence-First Mandate:* The judge prompt enforces that the model must quote the supporting evidence before generating numerical scores.
- **D-10: Hybrid Arbitration & Deterministic Veto (`HybridJudge`):**
  - If any critical deterministic check fails, the verdict is `FAIL` regardless of semantic LLM score.
  - Overall status: `PASS` (deterministic pass + semantic score $\ge 0.80$), `FAIL` (any deterministic failure or semantic score $<0.60$), or `INCONCLUSIVE` ($0.60 \le \text{semantic score} < 0.80$ with disagreement logged).

### 4. Evaluation Execution Harness (`forge/evaluator/harness.py`)
- **D-11: End-to-End Execution Traceability:**
  - Harness runs each `EvalCase` through `AgentRunner.run_turn(case.question)`.
  - Captures:
    - `case_id`, `category`, `execution_time_ms`.
    - `agent_response`, `tools_called`, `citations`.
    - `deterministic_verdict`, `semantic_verdict`, `final_status`.
    - `failure_reasons` (explicitly categorizing execution error vs factual failure vs refusal failure).
  - Never marks an unexecuted case as passed.

</decisions>

---

<specifics>
## Package & Module Scaffolding for Phase 3

```text
forge/
  ├── evaluator/
  │   ├── __init__.py
  │   ├── models.py                 # EvalCase, ExpectedFact, EvalDataset, EvalRunResult
  │   ├── generator.py              # Automatic Evaluation Generator & Evidence Verifier
  │   ├── harness.py                # Evaluation Execution Harness (runs cases against AgentRunner)
  │   └── cli.py                    # Evaluation runner CLI
  │
  ├── judge/
  │   ├── __init__.py
  │   ├── models.py                 # VerdictStatus, DeterministicChecks, SemanticChecks, JudgeVerdict
  │   ├── deterministic.py          # Deterministic Rule Engine (citations, tools, refusals, facts)
  │   ├── semantic.py               # Debiased Semantic LLM Judge
  │   ├── rubrics.py                # Explicit scoring rubrics & evidence-first prompt templates
  │   └── hybrid.py                 # Hybrid Judge combining deterministic veto + semantic score
```

## Test Suite Architecture for Phase 3
```text
tests/
  ├── test_eval_generator.py        # Case generation, >=20 distribution, evidence verification, rejection filter
  ├── test_judge_deterministic.py   # Output contract, citation mismatch, wrong refusal, tool violation
  ├── test_judge_semantic.py        # Semantic evaluation, position swap, verbosity bias defense, evidence quoting
  ├── test_eval_harness.py          # Harness execution, run result logging, error vs failure distinction
  └── test_phase3_multi_domain.py   # Multi-domain runs (Domain A HR & Domain B Maritime) + Live Ollama test
```
</specifics>
