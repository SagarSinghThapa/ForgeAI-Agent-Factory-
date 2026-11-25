# Repository Structure

**Mapped:** 2026-11-25

---

## Top-Level Layout

```
d:\forge ai\
├── forge/                      # Core Python factory, runtime, evaluator, judge, and FastAPI backend
├── web/                        # Next.js 15 App Router reviewer dashboard (TypeScript + Tailwind)
├── tests/                      # Pytest unit, integration, resilience, demonstration, and Playwright suites
├── artifacts/
│   ├── demonstrations/         # Frozen reference demos (demo_a_hr_policy, demo_b_maritime_spares, demo_c_healthcare_clinic)
│   ├── runs/                   # User/API-launched factory runs (uncommitted working outputs)
│   ├── audit_screenshots/      # Release audit Playwright proofs
│   └── debug_screenshots/      # GSD debugging proofs
├── scripts/                    # Reproducibility, security penetration, secret-scan, and E2E audit scripts
├── demonstrations/             # Source corpora and synthetic briefs for Demo A, Demo B, Demo C
├── .planning/                  # GSD project history (PROJECT.md, ROADMAP.md, phases/, debug/, codebase/)
├── .env.example                # Environment variable template (local .env untracked/gitignored)
└── pyproject.toml              # Python dependencies and pytest config
```

---

## Core Package Breakdown (`forge/`)

- **`forge/core/`**: Settings (`config.py`), structured exception taxonomy (`errors.py`), secret-scrubbing logger (`logging.py`), state machine (`state_machine.py`), LLM clients (`llm/{base,ollama,nemotron,factory,diagnostics}.py`), and security guards (`security/{path_guard,redos_guard,sanitizers}.py`).
- **`forge/ingestion/`**: Multi-format parsing (`parsers/{base,pdf_parser,docx_parser,csv_parser,txt_parser}.py`), sliding-window chunking (`chunker.py`), BM25 inverted index (`indexer.py`), and ingestion orchestration (`pipeline.py`).
- **`forge/intake/`**: Clarification interview & `StructuredRequirements` synthesis (`interviewer.py`, `models.py`).
- **`forge/guard/`**: Capability groundability evaluation (`checker.py`, `models.py`).
- **`forge/generator/`**: `AgentDefinition` schema (`models.py`), `SystemPromptBuilder` (`prompt_builder.py`), and `DeclarativeAgentGenerator` (`generator.py`).
- **`forge/tools/`**: `MCPGateway` (`gateway.py`), `BaseTool` (`base.py`), `ToolAttachmentGuard` (`attachment_guard.py`), and safe tool implementations (`registry/{calculator,csv_lookup,current_date,weather}.py`).
- **`forge/runner/`**: `AgentRunner` (`runner.py`), interactive CLI (`cli.py`), and trace/citation schemas (`models.py`).
- **`forge/retrieval/`**: `HybridRetriever` (`hybrid.py`) and `QueryExpander` (`expansion.py`).
- **`forge/evaluator/`**: `EvaluationGenerator` (`generator.py`), `EvaluationHarness` (`harness.py`), CLI (`cli.py`), and `EvalDataset` (`models.py`).
- **`forge/judge/`**: `DeterministicJudge` (`deterministic.py`), `SemanticJudge` (`semantic.py`), `HybridJudge` (`hybrid.py`), `rubrics.py`, `models.py`.
- **`forge/optimizer/`**: `FailureClassifier` (`classifier.py`), `SurgicalPatcher` (`patcher.py`), `OptimizationLoop` (`loop.py`), `models.py`.
- **`forge/reporter/`**: `HonestReporter` (`reporter.py`), `models.py`, `cli.py`.
- **`forge/factory/`**: `AgentFactoryOrchestrator` (`orchestrator.py`), `RecoveryManager` (`recovery.py`), `models.py`, `cli.py`, `runner_demo.py`.
- **`forge/api/`**: FastAPI `app.py`, `RunExecutionManager` (`manager.py`), Pydantic API schemas (`models.py`), and routers (`routes/{runs,artifacts,chat}.py`).

---

## Frontend Structure (`web/src/`)

- **`web/src/app/`**: `layout.tsx`, `globals.css`, `page.tsx` (tabbed single-page reviewer console with 2s run-status polling).
- **`web/src/lib/api.ts`**: Typed fetch client for all `/api/*` endpoints.
- **`web/src/components/`**:
  - `navbar.tsx` (run selector, tab switcher, sync & health indicator)
  - `runs/{run-history-table,run-launcher,pipeline-progress}.tsx`
  - `groundability/groundability-viewer.tsx`
  - `agent/agent-definition-viewer.tsx`
  - `evaluation/evaluation-matrix.tsx`
  - `reports/quality-report-viewer.tsx`
  - `chat/agent-chat-pane.tsx`
