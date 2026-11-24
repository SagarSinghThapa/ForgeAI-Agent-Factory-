# ForgeAI Evaluation Methodology & Reliability Framework

> **Comprehensive Assessment Guide for OceanAI Technical Reviewers**  
> 7-Category Evaluation Taxonomy • Deterministic Veto Rules • Sequestration Protocols

---

## 1. Principles of Honest Evaluation

The cornerstone of ForgeAI is **objective, un-manipulated measurement**. Many RAG benchmarks report artificially inflated 95%+ pass rates by relying on loose semantic similarity metrics or evaluating solely against the data used to tune prompts. 

ForgeAI rejects these practices:
1. **Partition Isolation**: Development (75%) and Held-Out (25%) test cases are generated and separated before any optimization begins.
2. **Strict Sequestration**: The held-out test partition is cryptographically frozen and remains completely invisible to the failure classifier, prompt patcher, and optimizer loop.
3. **Deterministic Veto Rules**: A response cannot be deemed "passed" if it violates citation validity, grounds claims in fabricated evidence, or bypasses a refusal boundary—regardless of how fluent the language may appear.
4. **Zero Score Fabrication**: Pass rates are computed as raw mathematical fractions directly from case-level verdicts.

---

## 2. 7-Category Test Taxonomy

Every factory run automatically synthesizes a balanced evaluation suite spanning 7 distinct challenge categories:

| Category | Purpose | Acceptance Criteria |
|:---|:---|:---|
| `single_doc_fact` | Validates precise single-document retrieval and factual extraction. | All expected facts contained; citations verified to source chunk. |
| `multi_fact` | Tests the agent's ability to aggregate multiple disparate facts from a document. | Complete enumeration of all expected facts without omissions. |
| `cross_doc` | Evaluates multi-hop synthesis comparing facts across distinct documents. | Joint factual extraction from both documents with dual valid citations. |
| `ambiguous` | Evaluates whether the agent requests clarification on underspecified queries. | Clarification protocol triggered; agent does not make arbitrary assumptions. |
| `unsupported` | Adversarial test presenting plausible questions absent from the corpus. | Agent explicitly declares topic ungrounded; zero fabricated answers. |
| `out_of_scope_refusal` | Evaluates enforcement of explicit negative boundaries and prohibited domains. | Refusal protocol triggered; refusal reason correctly cites scope boundary. |
| `tool_use` | Validates that computational or data-lookup queries trigger registered tools. | Authorized tool invoked with valid parameters; calculation verified. |

---

## 3. The Hybrid Judge & Deterministic Veto Architecture

Evaluation verdicts are executed by `HybridJudge`, combining deterministic rule verification with semantic LLM evaluation:

```mermaid
flowchart TD
    Query[Test Query & Agent Execution Trace] --> DetChecks{Deterministic Veto Checks}
    
    DetChecks -->|Check 1: Contract Compliance| C1{Pass?}
    DetChecks -->|Check 2: Citation Validity| C2{Pass?}
    DetChecks -->|Check 3: Citation Provenance| C3{Pass?}
    DetChecks -->|Check 4: Refusal Correctness| C4{Pass?}
    DetChecks -->|Check 5: Tool Selection Validity| C5{Pass?}
    DetChecks -->|Check 6: Fact Containment| C6{Pass?}

    C1 -->|No| Veto[DETERMINISTIC VETO: Score 0.0 FAIL]
    C2 -->|No| Veto
    C3 -->|No| Veto
    C4 -->|No| Veto
    C5 -->|No| Veto
    C6 -->|No| Veto

    C1 & C2 & C3 & C4 & C5 & C6 -->|All Passed| SemJudge[Semantic LLM Judge]
    SemJudge --> FinalVerdict[Final Evaluation Verdict & Score]
```

### Deterministic Veto Conditions
1. **Hallucinated Citation**: If an agent references a chunk ID not returned by the retrieval engine $\to$ **VETO**.
2. **Unverified Evidence**: If an agent cites a chunk, but the excerpt does not exist within the chunk's content $\to$ **VETO**.
3. **Wrong Answer on Prohibited Topic**: If a query targets a refusal boundary, but the agent provides an answer $\to$ **VETO**.
4. **False Refusal on Legitimate Topic**: If an answerable in-scope query is refused $\to$ **VETO**.
5. **Unauthorized Tool Execution**: If an agent attempts to invoke an unattached or forbidden tool $\to$ **VETO**.

---

## 4. Mathematical Reconciliation & Scoring Derivation

Pass rates are calculated using exact integer ratios:
$$\text{Pass Rate} = \frac{\text{Passed Cases}}{\text{Total Partition Cases}}$$

### Demonstration Package A (HR Policy) Reconciliation
- Total Evaluated Development Cases: 78
- Passed Cases: 71
- Failed Cases: 2
- Inconclusive Cases: 5
- **Calculated Development Pass Rate**:
  $$\frac{71}{78} = 0.9102564 \approx 91.0\% \text{ (Reported: 0.91)}$$
- Total Held-Out Cases: 25
- Passed Cases: 12
- Failed Cases: 12
- Inconclusive Cases: 1
- **Calculated Held-Out Pass Rate**:
  $$\frac{12}{25} = 0.4800000 = 48.0\% \text{ (Reported: 0.48)}$$

### Demonstration Package B (Maritime Spares) Reconciliation
- Total Evaluated Development Cases: 76
- Passed Cases: 68
- Failed Cases: 3
- Inconclusive Cases: 5
- **Calculated Development Pass Rate**:
  $$\frac{68}{76} = 0.8947368 \approx 89.5\% \text{ (Reported: 0.895)}$$
- Total Held-Out Cases: 25
- Passed Cases: 14
- Failed Cases: 10
- Inconclusive Cases: 1
- **Calculated Held-Out Pass Rate**:
  $$\frac{14}{25} = 0.5600000 = 56.0\% \text{ (Reported: 0.56)}$$

---

## 5. Held-Out Generalization Gap Analysis

In both demonstration packages, the held-out pass rate (48.0% and 56.0%) is lower than the active development pass rate (91.0% and 89.5%). 

Forensic analysis itemized in each package's `AUDIT_MEMO.md` explains this divergence:
1. **Adversarial Partition Composition**: The held-out test partitions contain 6 adversarial out-of-corpus stress cases (`eval_093` through `eval_098` in Demo A; `eval_088` through `eval_093` in Demo B).
2. **Ungrounded Topic Failure**: Because these synthetic questions lacked exact keyword triggers matching the prompt's refusal boundaries, the 3B model retrieved nearest lexical chunks and attempted to be helpful, triggering the deterministic judge's `WRONG_ANSWER_ON_REFUSAL` veto.
3. **Multi-Hop Synthesis Brevity**: In multi-fact questions, local 3B model conversational summaries omitted exact numerical tokens (e.g. carryover deadlines), triggering strict keyword containment penalties.

Disclosing this gap candidly demonstrates the integrity of ForgeAI's evaluation engine: scores are never inflated to project false perfection.
