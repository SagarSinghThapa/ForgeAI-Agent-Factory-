# ForgeAI Limitations, Trade-Offs & Honest Disclosures

> **Engineering Honesty & Technical Boundary Disclosure**  
> OceanAI Junior GenAI Engineer Recruitment Assignment

---

## 1. Overview

In accordance with the assignment guidelines, this document provides an honest, transparent accounting of the engineering trade-offs, model limitations, and architectural boundaries present in ForgeAI.

---

## 2. Core Technical Limitations

### 2.1 Local 3B Parameter Model Boundaries
- **Model In Use**: `llama3.2:3b` executed via Ollama local runtime.
- **Trade-off**: Zero cloud API key requirements and total privacy, but constrained context length and reasoning depth compared to 70B+ frontier models.
- **Observed Behavior**: The 3B model occasionally exhibits conversational brevity—providing accurate high-level summaries while omitting secondary clauses or specific numerical deadlines in multi-fact extraction questions.

### 2.2 Lexical BM25 Retrieval vs Dense Vector Embeddings
- **Retrieval Engine**: Okapi BM25 in-memory indexer ($k_1=1.5, b=0.75$).
- **Advantage**: Sub-5ms retrieval speed, zero GPU memory requirements, and deterministic reproduction without non-deterministic embedding float drift.
- **Boundary**: Strict lexical dependence. If a query uses vocabulary completely disjoint from the corpus without keyword overlap, BM25 may fail to rank the relevant chunk in the top-k results. While query expansion mitigates this, dense semantic retrieval would improve recall on highly paraphrased domain queries.

### 2.3 Out-of-Corpus Refusal Generalization
- **Behavior**: When presented with unexpected, out-of-corpus topics (e.g., sci-fi stress questions) that do not match explicit keyword boundaries in the system prompt, the agent attempts to be helpful by synthesizing an answer from the nearest lexical match.
- **Judge Action**: Caught and vetoed with 100% accuracy by the deterministic veto rule (`WRONG_ANSWER_ON_REFUSAL`), resulting in lower held-out pass rates (48.0% and 56.0%).
- **Remediation Path**: Incorporating a two-stage retrieval thresholding gate where chunks with lexical similarity scores below $\theta = 0.35$ automatically trigger a generic refusal protocol prior to model synthesis.

### 2.4 Sequential Optimization Loop Pacing
- **Constraint**: To prevent context pollution and catastrophic forgetting, the critic-optimizer evaluates patches sequentially against the development partition.
- **Trade-off**: While robust and regression-safe, running 3 complete evaluation iterations with a local 3B model requires 2–4 minutes of computation per run.

---

## 3. Deployment Readiness Assessment

Because of the held-out generalization gap on ungrounded topics, both demonstration packages are assigned an honest deployment verdict of:
$$\mathbf{NEEDS\_HUMAN\_REVIEW}$$

This verdict reflects professional engineering rigor: an agent should not be deployed autonomously to production without human review until out-of-corpus refusal protocols achieve $\ge 85\%$ reliability on held-out data.
