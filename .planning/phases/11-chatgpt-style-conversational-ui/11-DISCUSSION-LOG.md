# Phase 11 Discussion Log

**Date:** 2026-11-26  
**Topic:** Phase 11 — ChatGPT-Style Conversational UI (`projects/5250438811249668813`)

## Decisions Locked
1. **Stitch Design Reference:** Verified `projects/5250438811249668813` (*ForgeAI Design System Workspace*) containing 15 canonical desktop screens (`01`–`15`) and the `Orchestrator Dark` design system.
2. **Frontend Routing & Shell:** Unified workspace shell in `web/src/app/page.tsx` with URL query-param synchronization (`/?view=...&run=...`) for instant client transitions and zero reload loss across sidebar, composer, progress, and `440px` right inspector drawers.
3. **Clarification & File Staging:** Two-step staged draft flow (`POST /api/runs/clarify` validates & stages files once returning `draft_id` + `<= 5` `IntakeInterviewer` questions; `POST /api/runs` accepts `draft_id` + `clarification_answers` while preserving direct file uploads for unattended runs).
4. **Component Reuse:** Keep existing `web/src/components/` names and typed `lib/api.ts` data logic, restyling and composing them into the `Orchestrator Dark` sidebar + header + `440px` docked inspector layout.
5. **Backend Artifact Gaps Closed:** Add `GET /api/runs/{run_id}/knowledge` (`ingestion_manifest.json` + chunks) and `GET /api/runs/{run_id}/optimization` (`optimization_history.json`), plus optional provider/token telemetry fields on `RunSummaryResponse` and `RunStatusResponse`.
