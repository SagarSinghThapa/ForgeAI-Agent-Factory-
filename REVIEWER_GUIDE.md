# OceanAI Technical Reviewer & Evaluator Walkthrough Guide (v1.1)

> **Quick-Start & Verification Manual for Technical Hiring Evaluators**  
> OceanAI Junior GenAI Engineer Campus Recruitment 2026

---

## 1. Environment & Startup Options

### Option A: Local Development Servers
```bash
# 1. Configure server-side environment
cp .env.example .env
# Populate NVIDIA_API_KEY in .env for hosted Nemotron (or ensure local Ollama is running)

# 2. Terminal 1 — Start FastAPI REST Core (:8000)
uvicorn forge.api.app:app --host 127.0.0.1 --port 8000

# 3. Terminal 2 — Start Next.js 15 Workspace UI (:3000)
cd web && npm run dev -- -p 3000
```

### Option B: Docker Compose (Single-Instance Durable Volume)
```bash
cp .env.example .env
docker compose up --build -d
# Services: Frontend http://localhost:3000 | Backend API http://127.0.0.1:8000/docs
```

*(Note: When `FORGE_API_TOKEN` is configured on a public host, anonymous reviewers can inspect all public `demo_*` packages immediately and enter the reviewer token via the top-right **Access Key** button in the header to unlock new agent builds and private runs.)*

### Option C: Unattended Factory CLI & Standalone `runnable_agent`
```bash
# Unattended factory CLI (requires NVIDIA_API_KEY in .env for nemotron, or local Ollama)
python -m forge.cli run --brief "Build an HR policy assistant..." --corpus ./docs --provider nemotron

# Standalone runnable_agent execution
python artifacts/demonstrations/demo_a_hr_policy/runnable_agent/run_agent.py --query "What is the annual leave policy?"
```

### Known Limitations
- Lexical BM25 retrieval only (no dense vector embeddings).
- Strict `GroundabilityGuard` may refuse ambiguous/partial-coverage queries (`LIMITATIONS.md`).
- Single-instance SQLite (`forge.db`) persistence.

---

## 2. Reviewing Pre-Built Demonstrations & Live Runs
- **Public Demonstrations (`artifacts/demonstrations/`):**
  - `demo_a_hr_policy` (HR & Benefits — `91.0%` dev / `48.0%` held-out, `NEEDS_HUMAN_REVIEW`)
  - `demo_b_maritime_spares` (Maritime Spares — `89.5%` dev / `56.0%` held-out, `NEEDS_HUMAN_REVIEW`)
  - `demo_c_healthcare_clinic` (Healthcare Clinic — `93.3%` dev / `60.0%` held-out, `NEEDS_HUMAN_REVIEW`)
- **Live NVIDIA Nemotron Acceptance Runs (`artifacts/runs/`):**
  - `college_placement_nemotron_1795616971` (Phase 10 unattended E2E — `64` calls, `76.5%` dev / `60.0%` held-out)
  - `college_placement_p11_1795692589` (Phase 11 clarified journey — `101` calls, `81.2%` dev / `80.0%` held-out, `conditional_approval`)

---

## 3. Navigating the Conversational Workspace (`Orchestrator Dark`)
1. **+ New Agent (`/` or `?view=new`):** Enter brief, attach `.txt`/`.md`/`.csv`/`.pdf`/`.json`/`.yaml`/`.yml`/`.log`/`.docx` files, select `NVIDIA Nemotron 3.5 Lightning` or local `Ollama`, and click **Clarify & Plan**.
2. **Conversational Clarification (`?view=clarify`):** Review up to 5 real `IntakeInterviewer` questions, accept defaults or provide overrides.
3. **Requirements Review (`?view=review`):** Inspect staged corpus/rules and click **Confirm & Build Agent**.
4. **Factory Build Progress (`?view=progress`):** Watch live 9-stage telemetry, **Cancel Run**, or **Resume From Checkpoint** (survives backend restarts via SQLite `forge.db`).
5. **Workspace & Contextual Inspectors (`?view=agents|knowledge|evals|playground|reports|blueprint|optimization`):** Inspect indexed chunks, test-case verdicts, live chat + citations/refusals, honest quality reports, agent JSON export, and optimizer unified diffs.

---

## 4. Verification Suite

```bash
# Offline regression (unit, API, persistence, security, deployment manifests)
pytest -m "not live_llm and not browser_e2e" -q --timeout=60

# Playwright E2E across 390px / 768px / 1024px / 1440px (with UI + API servers running)
pytest -m browser_e2e -v --timeout=180

# Historical demonstration integrity & secret scan
pytest tests/test_audit_verification.py tests/test_demonstrations.py -v --timeout=60
python scripts/scan_secrets.py
```
