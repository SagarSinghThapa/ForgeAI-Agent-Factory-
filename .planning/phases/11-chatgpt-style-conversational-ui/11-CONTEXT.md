# Phase 11: ChatGPT-Style Conversational UI — Context & Locked Decisions

**Phase:** 11 (v1.1 Phase 5)  
**Requirements:** `UI-01`, `UI-02`, `UI-03`, `UI-04`, `UI-05`  
**Authoritative Design Reference:** Google Stitch Project `projects/5250438811249668813` (**ForgeAI Design System Workspace**, 15 canonical desktop screens, `Orchestrator Dark` design system)  
**Status:** Context Locked — Ready for `/gsd-plan-phase 11`

---

## 1. Canonical Stitch Screen Mapping (15 Approved Screens)

| Screen # | Stitch Screen Name | Stitch Screen ID | ForgeAI Workspace View / State |
| :-: | :--- | :--- | :--- |
| `01` | `ForgeAI — Screen 01: New Agent Home` | `37229ee6e39541408d7455d7e8323c5d` | `?view=new` — Conversational composer, corpus attachments, Nemotron/Ollama model selector |
| `02` | `ForgeAI — Screen 02: Conversational Clarification` | `63028ae2fff046409d8c3a71a4b52e69` | `?view=clarify` — Inline `<= 5` `IntakeInterviewer` questions with default/custom answers |
| `03` | `ForgeAI — Screen 03: Requirements Review` | `30c504d6e88c4b23a02051ffe39295ac` | `?view=review` — Pre-build scope, refusal boundaries & confirm build gate |
| `04` | `ForgeAI — Screen 04: Factory Build Progress` | `32b357f3b3e746d4bea3a85cca679ac2` | `?view=progress` — Live 9-stage stepper, real stage durations, provider/token telemetry & resume |
| `05` | `ForgeAI — Screen 05: My Agents` | `45035def95b14122906d29749024be1c` | `?view=agents` — Fleet cards/table with readiness badges, pass rates & model metadata |
| `06` | `ForgeAI — Screen 06: Knowledge Base` | `7dc90360a7ad4a78940abada85acd281` | `?view=knowledge` — Indexed corpus documents & chunk counts (inspector closed) |
| `07` | `ForgeAI — Screen 07: Knowledge Base (Inspector Open)` | `0d8aca66c31d4c6d896d60de69de971c` | `?view=knowledge` — `440px` right drawer showing chunk passages & provenance |
| `08` | `ForgeAI — Screen 08: Evaluations Overview` | `1748e4316b6f43b283e7b56ab9d1ae6a` | `?view=evals` — Dev/held-out pass rates, categories & test case list (inspector closed) |
| `09` | `ForgeAI — Screen 09: Evaluations (Inspector Open)` | `065dde47e1694fdbaed5eb1e7429947b` | `?view=evals` — `440px` right drawer with deterministic checks, semantic verdict & trace |
| `10` | `ForgeAI — Screen 10: Agent Playground` | `519cc8c1f3f84709830d4fdaa605ba9d` | `?view=playground` — Interactive agent chat with citations & refusal banners (inspector closed) |
| `11` | `ForgeAI — Screen 11: Agent Playground (Evidence Inspector Open)` | `f4cbc62ec08f475db7addc6951ef9bcd` | `?view=playground` — `440px` right drawer showing cited chunk excerpts & tool calls |
| `12` | `ForgeAI — Screen 12: Quality Reports` | `3cdc873a02e241a19cde868e658016e9` | `?view=reports` — Honest quality report summary & scorecards (inspector closed) |
| `13` | `ForgeAI — Screen 13: Quality Reports (Audit Inspector Open)` | `2cd7b6ad0382464d8dc8bf310ad46f28` | `?view=reports` — `440px` right drawer showing `quality_report.md` / `AUDIT_MEMO.md` / raw JSON |
| `14` | `ForgeAI — Screen 14: Advanced Reviewer (Agent Blueprint)` | `f5a72b25e0b84bf78910a4e01e253f13` | `?view=blueprint` — System prompt, approved scope, refusal boundaries, tools & output contract |
| `15` | `ForgeAI — Screen 15: Advanced Reviewer (Optimization)` | `555a2d87a73944fcacbe63eaf75c5055` | `?view=optimization` — Iteration scorecards, accepted/rejected patches & unified diffs |

---

## 2. Locked Frontend Architecture & Design System
- **Routing & State:** Unified Next.js 15 App Router workspace shell in `web/src/app/page.tsx` with URL query-param synchronization (`/?view=...&run=<runId>`) for instant state transitions, persistent left sidebar + top header, and a `440px` docked right Contextual Inspector drawer (`#252630`, `border-l border-[#30313B]`) on Screens `06`/`07`, `08`/`09`, `10`/`11`, and `12`/`13`.
- **Design Tokens (`Orchestrator Dark`):**
  - `colorMode: DARK`, `#000000` sidebar, `#131318` primary background/surface, `#202128` card surface, `#191A20` composer/input, `#252630` elevated inspector, `#30313B` subtle border, `#5940FF` primary CTA (`#8270FF` hover), `#10B981` success, `#F59E0B` warning, `#EF4444` danger, `#F5F5F7` primary text, `#A1A1B5` muted text.
  - Fonts: `Geist` (headlines), `Inter` (body), `JetBrains Mono` (labels, run IDs, code/JSON, citations).
- **Component Reuse Strategy:** Preserve and restyle existing `web/src/components/` (`RunLauncher`, `PipelineProgress`, `RunHistoryTable`, `GroundabilityViewer`, `AgentDefinitionViewer`, `EvaluationMatrix`, `QualityReportViewer`, `AgentChatPane`, `Navbar`) into the new `Orchestrator Dark` shell, adding focused components for the persistent sidebar, conversational clarification cards, requirements review card, knowledge base viewer, optimization diff viewer, and shared `440px` contextual inspector drawer.

---

## 3. Locked Backend Additions (Minimal & Strictly Grounded)
- **Preserve All Existing Routes & Contracts:** Keep `GET /api/health`, `GET /api/runs`, `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/resume`, `POST /api/runs/{id}/chat`, and `GET /api/runs/{id}/{manifest,groundability,agent,evaluation,report,artifacts}` intact and backwards-compatible.
- **Staged Clarification Flow (`POST /api/runs/clarify` + `POST /api/runs` extension):**
  - `POST /api/runs/clarify` validates uploaded corpus files once (same security/size/extension/duplicate checks as `create_run`), stages them under a temporary `draft_id`, generates a real document summary, runs `IntakeInterviewer.generate_questions()` (`<= 5` questions) using `resolve_llm_client(..., strict=True)`, and returns `{ draft_id, files, questions, draft_requirements_preview }`.
  - `POST /api/runs` accepts optional `draft_id` + `clarification_answers` JSON alongside direct `files` upload (preserving unattended CLI/E2E script compatibility). `AgentFactoryOrchestrator._run_stage_intake()` applies user-provided `ClarificationAnswer` items when present.
- **New Read-Only Artifact Routes:**
  - `GET /api/runs/{run_id}/knowledge`: Returns `ingestion_manifest.json` document list and chunk metadata/previews for Screens `06`–`07`.
  - `GET /api/runs/{run_id}/optimization`: Returns `optimization_history.json` (scorecards, accepted/rejected patches, unified diffs) for Screen `15`.
- **Telemetry Exposure:** Add optional `execution_mode`, `provider`, `model_name`, `llm_calls_count`, `retry_count`, `llm_latency_ms`, `token_usage`, and `fallback_used` fields to `RunSummaryResponse` and `RunStatusResponse` sourced strictly from `manifest.json` / `run_status.json` / active orchestrator state.

---

## 4. Non-Negotiable Constraints & Acceptance Criteria
- Zero mocked inference, zero fake progress timers, zero hardcoded policy answers, and zero API keys exposed to the frontend.
- Preserve NVIDIA Nemotron + Ollama strict provider selection, deterministic judge vetoes, dev/held-out isolation, optimization rollback, truthful `needs_human_review` / `ready` verdicts, and untouched `artifacts/demonstrations/`.
- **Verification Gate:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass with 0 errors/warnings; offline pytest + Playwright `browser_e2e` pass across sidebar, clarification flow, build progress, knowledge/eval/playground/report inspectors, blueprint, and optimization views with 0 page/React errors.
