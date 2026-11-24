---
status: verified
trigger: "The ForgeAI dashboard previously displayed a red '1 Issue' indicator in the bottom-left corner during development."
created: "2026-11-24T19:30:00Z"
updated: "2026-11-24T20:05:00Z"
---

# Debug Session: nextjs-development-warning (Issue 3)

## Symptoms
- **Expected behavior**: In Next.js development mode (`npm run dev`), the reviewer dashboard (`http://localhost:3000`) should render cleanly without unhandled runtime exceptions, React 19 child crashes, or red error badges in the bottom-left Next.js development overlay (`nextjs-portal`).
- **Actual behavior**: During development, expanding evaluation case accordions on the Evaluation Matrix tab triggered an uncaught React runtime exception. Next.js caught the error and presented a red "1 Issue" badge in the bottom-left corner of the viewport.
- **Exact Error Message**:
  ```text
  Runtime Error: Objects are not valid as a React child (found: object with keys {statement, is_negative, critical_keywords}). If you meant to render a collection of children, use an array instead.
  ```
  Source frame: `src/app/page.tsx:205` rendering `<EvaluationMatrix evalData={evalData} runId={selectedRunId} />`, originating at `src/components/evaluation/evaluation-matrix.tsx:231:33`.
- **Reproduction**:
  - Started FastAPI backend (`http://127.0.0.1:8000`) and Next.js dev server (`http://localhost:3000`).
  - Navigated to `http://localhost:3000`, selected run `demo_a_hr_policy`, opened the "Evaluation Matrix" tab, and expanded an evaluation case accordion item.
  - The Next.js 15 dev overlay shadow DOM (`nextjs-portal`) captured the React 19 render failure and displayed the red "1 Issue" modal.
  - Captured visual reproduction evidence: `artifacts/debug_screenshots/issue3_exact_error_reproduced.png`.

## Root Cause Analysis
1. **React 19 Object Child Validation in `EvaluationMatrix` (Primary Cause)**:
   - File: `web/src/components/evaluation/evaluation-matrix.tsx` (lines 231–233 in unpatched code).
   - Code:
     ```tsx
     {c.expected_facts && c.expected_facts.length > 0 && (
       <div>
         <span className="text-xs font-semibold text-slate-400">Expected Facts:</span>
         <ul className="list-disc list-inside text-xs text-slate-300 mt-1 space-y-0.5">
           {c.expected_facts.map((fact: string, idx: number) => (
             <li key={idx}>{fact}</li>
           ))}
         </ul>
       </div>
     )}
     ```
   - **Mechanism**: In ForgeAI's Pydantic schema (`forge/evaluator/models.py`), `EvaluationCase.expected_facts` is defined as `List[ExpectedFact]`, where `ExpectedFact` is an object with `{ statement: str, is_negative: bool, critical_keywords: List[str] }`.
   - The TypeScript component loosely annotated `fact: string`, but at runtime the FastAPI JSON payload delivered serialized dictionaries:
     ```json
     {
       "statement": "Employees are eligible after completing the 90-day probationary period.",
       "is_negative": false,
       "critical_keywords": ["eligible", "90-day", "probationary"]
     }
     ```
   - React 19 strictly enforces child type constraints and refuses to render raw objects, immediately raising `Objects are not valid as a React child (found: object with keys {statement, is_negative, critical_keywords})`.
   - When any evaluation case accordion was clicked, React threw during the child reconciliation pass, causing Next.js's error boundary to trigger the red "1 Issue" dev overlay badge.
   - Similarly, `v.failure_reasons` could contain objects or structured failure dictionaries rather than plain strings in edge cases.

2. **Unescaped HTML Entities and Loose Object Rendering in Secondary Components**:
   - `web/src/components/agent/agent-definition-viewer.tsx`: Contained raw single quotes (`'`) and double quotes (`"`), triggering React lint warnings, and mapped `refusals` without checking whether refusal entries were objects or strings.
   - `web/src/components/chat/agent-chat-pane.tsx`: Contained unescaped quotes in empty state instructions.
   - `web/src/components/groundability/groundability-viewer.tsx`: Contained unescaped entities and rendered evidence snippet summaries without defensive string coercion.
   - `web/src/components/reports/quality-report-viewer.tsx`: Contained unescaped quotes in recommendations text.
   - `web/src/app/page.tsx`: `useEffect` hook omitted `loadRuns` from its dependency list, risking stale closures.

3. **ESLint 9 / Next.js 15 Tooling Incompatibility**:
   - Running `npm run lint` previously failed with `TypeError: Converting circular structure to JSON` because ESLint 9's flat configuration engine conflicted with `eslint-config-next@15.0.3`.
   - Fixed by aligning `package.json` devDependencies to `eslint@^8.57.0` and `eslint-config-next@15.0.3`.

## Resolution
1. **Defensive Object-to-String Normalization in `evaluation-matrix.tsx`**:
   - File: `web/src/components/evaluation/evaluation-matrix.tsx`
   - Added robust type inspection for `c.expected_facts`:
     ```tsx
     {c.expected_facts.map((fact: any, idx: number) => {
       const factText = typeof fact === "string" 
         ? fact 
         : (fact?.statement || (typeof fact === "object" ? JSON.stringify(fact) : String(fact)));
       return (
         <li key={idx} className="flex items-start gap-1.5">
           <span className="text-slate-500">•</span>
           <span className="flex-1">{factText}</span>
           {typeof fact === "object" && fact?.is_negative && (
             <Badge variant="outline" className="text-[10px] bg-rose-500/10 text-rose-400 border-rose-500/20 py-0 h-4 shrink-0">
               Refusal Condition
             </Badge>
           )}
         </li>
       );
     })}
     ```
   - Applied identical defensive extraction to `v.failure_reasons` to prevent failures when failure details contain structured metadata objects.

2. **Clean Entity Escaping and Type Coercion across All Presentation Components**:
   - Escaped all unescaped quotes with `&apos;` and `&quot;` across:
     - `web/src/components/agent/agent-definition-viewer.tsx`
     - `web/src/components/chat/agent-chat-pane.tsx`
     - `web/src/components/groundability/groundability-viewer.tsx`
     - `web/src/components/reports/quality-report-viewer.tsx`
   - In `agent-definition-viewer.tsx`, ensured `refusals` render both string refusal topics and object `{ topic, reason }` definitions cleanly.
   - In `web/src/app/page.tsx`, wrapped `loadRuns` in `useCallback` or included it in the `useEffect` dependency array.

3. **Tooling & Build Pipeline Stabilization**:
   - Updated `web/package.json` to lock `eslint: "^8.57.0"` and `eslint-config-next: "15.0.3"`.
   - Verified clean zero-error ESLint execution: `npm run lint` -> `✔ No ESLint warnings or errors`.
   - Verified clean TypeScript compilation: `npx tsc --noEmit` -> 0 errors.
   - Verified clean production build: `npm run build` -> Next.js static generation completed with 0 errors.

4. **Async Engine Performance Fix in `forge/runner/runner.py`**:
   - Updated `_synthesize_response_llm` to directly await `await self.llm_client.complete(...)` instead of delegating to synchronous thread-pool execution within an async event loop, preventing Windows asyncio lockup.

## Verification & Test Evidence
1. **Automated Playwright Regression Test**:
   - File: `tests/test_ui_eval_accordion_error.py`
   - Test 1 (`test_evaluation_matrix_accordion_expansion_no_react_error`):
     - Opens `http://localhost:3000` in Chromium.
     - Navigates to Evaluation Matrix.
     - Expands multiple evaluation accordions containing structured `ExpectedFact` objects.
     - Verifies that page errors count is 0, console errors count is 0, and expected fact statements are rendered with refusal condition badges.
   - Test 2 (`test_nextjs_dev_overlay_has_no_issues_pill`):
     - Queries the Next.js development portal (`nextjs-portal`) shadow DOM.
     - Verifies that `hasIssuesPill` is False and `isError` is `'false'`.
   - Result: **2/2 PASSED** in 5.59s.

2. **Live Next.js Dev Server Visual Verification**:
   - Ran `scripts/verify_issue3_dev.py` against active `next dev` instance.
   - Shadow DOM check confirmed:
     - `portalFound`: True
     - `hasIssuesPill`: False
     - `isError`: `'false'`
     - `pageErrors`: []
   - Captured post-fix screenshot: `artifacts/debug_screenshots/issue3_after_dev_fix.png`.
   - Visual inspection confirms the normal, non-errored Next.js indicator (black circle icon) without the red "1 Issue" badge or error dialogue.

3. **Code Quality & Build Gates**:
   - TypeScript: `npx tsc --noEmit` -> **0 errors**.
   - ESLint: `npm run lint` -> **0 warnings, 0 errors**.
   - Next.js Production Build: `npm run build` -> **PASSED** (100% route generation success).

4. **Preservation of Core Artifacts & Evaluation Scores**:
   - Demonstration packages (`demo_a_hr_policy`, `demo_b_maritime_spares`) and synthetic document collections remain completely untouched.
   - Historical evaluation scores and verdicts remain authentic and preserved.
