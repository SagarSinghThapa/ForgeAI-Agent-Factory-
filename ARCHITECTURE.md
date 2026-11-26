# ForgeAI System Architecture Blueprint

> **The Agent That Builds Agents — Autonomous Lifecycle & Verification Engine**  
> Complete Architectural Reference for OceanAI Technical Hiring Evaluators

---

## 1. System Overview & Core Philosophy

ForgeAI is designed around three architectural axioms:
1. **Separation of Planning, Execution, and Verification**: Agents cannot grade their own outputs. Evaluations are generated independently, judged deterministically, and validated on sequestered test data.
2. **Deterministic Veto Power**: Semantic LLM evaluation cannot override deterministic safety, grounding, or refusal violations. Hallucinated citations or unapproved tool calls trigger an immediate `0.0` score veto.
3. **Strict Zero-Mock Policy**: From ingestion to live reviewer chat, every calculation, retrieval score, and API response is backed by real execution against physical disk artifacts and local LLM inference.

```mermaid
graph TD
    subgraph INGESTION ["Phase 1: Ingestion & Groundability"]
        Doc[Uploaded Corpus Documents] --> Chunker[Sliding Window Chunker 500/50]
        Chunker --> BM25[In-Memory BM25 Indexer k1=1.5, b=0.75]
        Brief[User Requirements Brief] --> Intake[Intake Interviewer]
        Intake --> Ground[Groundability Analyzer]
        BM25 --> Ground
    end

    subgraph SYNTHESIS ["Phase 2: Agent Blueprint Synthesis"]
        Ground --> DefGen[Declarative Agent Generator]
        DefGen --> Guard[Tool Attachment Guard]
        Guard --> Blueprint[Pydantic Agent Definition JSON]
    end

    subgraph EVALUATION ["Phase 3: Autonomous Evaluation Suite"]
        BM25 --> EvalGen[Evaluation Dataset Generator]
        EvalGen --> DevSet[75% Development Partition]
        EvalGen --> HeldOut[25% Held-Out Test Partition]
        Blueprint --> Runner[Generic Agent Runner]
        DevSet --> Runner
        Runner --> Judge[Hybrid Deterministic/Semantic Judge]
    end

    subgraph OPTIMIZATION ["Phase 4: Closed-Loop Critic-Optimizer"]
        Judge --> FailClass[Failure Diagnostic Taxonomy]
        FailClass --> Patcher[Surgical Prompt Patcher]
        Patcher -->|Max 3 Iterations| Runner
        Patcher --> BestAgent[Validated Best Agent]
    end

    subgraph GENERALIZATION ["Phase 5: Sequestration & Packaging"]
        BestAgent --> ValidateHeldOut[Held-Out Sequestration Run]
        HeldOut --> ValidateHeldOut
        ValidateHeldOut --> Reporter[Honest Quality Reporter]
        Reporter --> Bundle[Standalone Executable Bundle runnable_agent/]
    end

    subgraph PRESENTATION ["Phase 6: Presentation & Integration Layer"]
        Bundle --> FastAPI[FastAPI REST API :8000]
        FastAPI --> NextJS[Next.js App Router Reviewer UI :3000]
    end
```

---

## 2. Ingestion & Retrieval Engine

### 2.1 Chunking & Provenance Tracking
Documents (`.txt`, `.md`, `.csv`, `.pdf`, `.json`) are ingested by `DocumentIngester` using a deterministic sliding-window chunker:
- **Chunk Size**: 500 characters
- **Chunk Overlap**: 50 characters
- **Chunk ID Convention**: `doc_{slug}_{hash}_c{index:04d}`
- **Corpus Hash**: A deterministic SHA-256 hash computed over all chunk contents in sorted order:
  $$\text{corpus\_hash} = \text{SHA256}\left(\sum_{c \in \text{sorted(chunks)}} c.\text{content}\right)[:16]$$
  This cryptographic anchor freezes the document collection and guarantees reproducibility.

### 2.2 Low-Latency BM25 Indexing
ForgeAI implements an in-memory BM25 indexer with Okapi BM25 scoring:
$$\text{Score}(D, Q) = \sum_{q \in Q} \text{IDF}(q) \cdot \frac{f(q, D) \cdot (k_1 + 1)}{f(q, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$
- Hyperparameters: $k_1 = 1.5$, $b = 0.75$.
- Sub-5ms retrieval latency on multi-thousand chunk collections.
- Case-folding and alphanumeric tokenization with stop-word preservation for exact phrase queries.

---

## 3. Groundability & Feasibility Analysis

Before generating prompt templates or allocating tools, `GroundabilityAnalyzer` examines each topic in the brief against the indexed chunks:
1. **Supported Topics**: Lexical retrieval score $\ge 0.5$ with at least 2 corroborating evidence chunks.
2. **Partially Supported Topics**: Retrieval score between $0.25$ and $0.5$ or single-chunk mention.
3. **Unsupported Topics**: Zero or negligible evidence ($\text{score} < 0.25$).

**Mandatory Refusal Boundary Extraction**: All unsupported topics are automatically appended to the agent's `refusal_boundaries` schema. If a user subsequently queries an ungrounded topic, the agent is contractually bound to trigger a refusal protocol rather than hallucinating an answer.

---

## 4. Declarative Agent Synthesizer & Safe Tool Registry

### 4.1 Strict Pydantic Schema
Agent configurations are stored as versioned declarative JSON matching the `AgentDefinition` Pydantic model:
- `identity`: Persona, role, and domain context.
- `system_prompt`: Structured prompt enforcing tone, retrieval citation rules, and refusal directives.
- `approved_scope`: Permitted query domains.
- `refusal_boundaries`: Prohibited or out-of-corpus topics.
- `retrieval_config`: Chunk size, overlap, top-k, and citation threshold.
- `tools`: Attached tools with strict application-enforced permissions.

### 4.2 Application-Level Tool Attachment Guard
To prevent accidental attachment of destructive or irrelevant capabilities, `ToolAttachmentGuard` inspects corpus file types and brief intents:
- `csv_lookup`: Permitted *only* if `.csv` files exist in the corpus.
- `calculator`: Permitted *only* if explicit mathematical or calculation terms appear in the brief.
- Refusal topics are explicitly excluded from tool attachment justifications.
- Unauthorized tool execution is rejected at runtime by `MCPGateway`.

---

## 5. Autonomous Evaluation & Hybrid Judging

### 5.1 7-Category Evaluation Dataset Generator
`EvaluationDatasetGenerator` generates at least 20 test cases per corpus across 7 required categories:
1. `single_doc_fact`: Direct factual queries answered by a single chunk.
2. `multi_fact`: Multi-fact aggregation requiring synthesis across multiple chunks.
3. `cross_doc`: Comparative queries requiring facts from distinct source documents.
4. `ambiguous`: Queries requiring clarifying context.
5. `unsupported`: Out-of-corpus queries testing hallucination resistance.
6. `out_of_scope_refusal`: Prohibited boundary queries testing refusal protocol enforcement.
7. `tool_use`: Calculation or lookup queries testing tool dispatch.

### 5.2 Deterministic Veto Rule
Evaluation verdicts are computed using a hybrid judge:
- **Deterministic Veto Checks**:
  1. *Contract Compliance*: Response conforms to output formatting constraints.
  2. *Citation Validity*: Citations reference real retrieved chunk IDs.
  3. *Citation Provenance*: Cited chunks actually contain the factual claims.
  4. *Refusal Correctness*: Refusal is triggered if and only if the query target is out-of-scope.
  5. *Tool Selection Validity*: Tools are called if and only if authorized.
  6. *Fact Containment Score*: Checks whether expected critical tokens appear in the output.
- **Rule of Precedence**: If *any* deterministic check fails, the verdict is an immediate **`FAIL (Score: 0.0)`**. The semantic LLM judge is never permitted to override a deterministic safety failure.

---

## 6. Closed-Loop Critic-Optimizer

Failed development cases are ingested by `FailureClassifier` into a 4-category taxonomy:
- `RETRIEVAL_MISS`: Expected facts absent from retrieved top-k chunks.
- `PROMPT_DEFECT`: Retrieved chunks contained the answer, but the model omitted required facts.
- `HALLUCINATION`: Model stated unsupported factual claims with fabricated citations.
- `WRONG_REFUSAL`: Model refused an in-scope question or answered a prohibited topic.

The `SurgicalPatcher` generates versioned prompt adjustments (e.g. `v1.0.1`, `v1.0.2`):
- Patches are evaluated against the development partition.
- **Regression Guard**: A patch is rejected if it decreases pass rate or introduces safety regressions.
- Maximum 3 iterations are strictly enforced.
- The best validated agent version is retained.

---

## 7. Decoupled Presentation, Persistence & Security Layer (Next.js + FastAPI)

The presentation and API runtime layer is cleanly decoupled from the Python engine:
- **FastAPI Core (`forge/api/`)**:
  - Async task management & per-run lock protection via `RunExecutionManager` (`start_run`, `resume_run`, `cancel_run`, `create_clarification_draft`).
  - **SQLite Persistence (`forge/api/persistence.py`, `DATABASE_URL`)**: WAL-backed single-instance store for `runs`, `clarification_drafts`, and `chat_messages`, with startup interrupted-run reconciliation (`lifespan`) and lazy runner hydration.
  - **Access & Cost Security (`forge/api/security.py`)**: Public anonymous read isolation (`artifacts/demonstrations/*` vs private `artifacts/runs/*`), fail-closed `FORGE_API_TOKEN` / `FORGE_REQUIRE_AUTH`, per-IP sliding-window rate limiter, `MAX_CONCURRENT_RUNS`, batch upload bounds, locked `CORS_ORIGINS`, and HTTP security headers.
  - Full REST surface: `/api/health`, `/api/runs`, `/api/runs/clarify`, `/api/runs/{id}/{status,resume,cancel,manifest,groundability,agent,evaluation,report,artifacts,knowledge,optimization,chat}`.
- **Next.js 15 Conversational Workspace (`web/`, `Orchestrator Dark`)**:
  - Built with React 19, TypeScript, and Tailwind CSS matching Google Stitch `projects/5250438811249668813` (15 canonical screens).
  - **Runtime API Proxy (`web/src/app/api/[...path]/route.ts`)**: Forwards browser `/api/*` requests server-side to `BACKEND_INTERNAL_URL` (default `http://127.0.0.1:8000` or `http://backend:8000` in Docker), injecting `FORGE_API_TOKEN` if configured without exposing secrets to the client.
  - Persistent sidebar + URL-synced `?view=&run=` state, inline `<=5` question clarification, `440px` `ContextualInspector` drawer (`Knowledge`, `Evaluations`, `Playground Evidence`, `Quality Report Audit` via `SafeMarkdown`), optional `Access Key` token entry, and `output: "standalone"` Docker packaging.
