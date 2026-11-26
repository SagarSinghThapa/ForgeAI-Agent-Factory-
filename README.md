# ForgeAI v1.1 — The Agent That Builds Agents

> **OceanAI Recruitment Submission — Junior GenAI Engineer (Campus 2026)**  
> **Autonomous Multi-Agent Factory, Verification Engine & Conversational Workspace**  
> Hosted NVIDIA Nemotron 3.5 Lightning & Local Ollama • Strict Zero-Mock Policy • Restart-Safe SQLite Persistence

---

## Executive Overview

**ForgeAI** transforms an unseen requirements brief and an unindexed document corpus (`.txt`, `.md`, `.csv`, `.pdf`, `.json`, `.yaml`, `.yml`, `.docx`) into an evaluated, grounded, standalone AI agent:
1. **Ingests & Indexes Corpus Files** with path-traversal, duplicate-filename, extension, and empty-corpus guards into a BM25 lexical index (`k1=1.5`, `b=0.75`).
2. **Staged Interactive Clarification (`<= 5` Questions):** Generates targeted clarifying questions via `IntakeInterviewer` (`POST /api/runs/clarify` backed by TTL-managed drafts) or runs unattended with conservative defaults.
3. **Adversarial Groundability Screening:** Partitions candidate capabilities into *supported*, *partially supported*, and *unsupported* refusal boundaries via `GroundabilityGuard`.
4. **Declarative Agent Blueprint Synthesis:** Emits Pydantic `AgentDefinition` specs, system prompts, and allowlisted safe tools (`CalculatorTool`, `CSVLookupTool`, `CurrentDateTool`).
5. **Evidence-Backed Evaluation & Closed-Loop Optimization:** Auto-generates `>= 20` cases across 7 categories (`75%` dev / `25%` frozen held-out), runs bounded `<= 3` optimization iterations with deterministic vetoes (`DETERMINISTIC_VETO`) and automatic regression rollback.
6. **Honest Quality Reporting & Standalone Bundle:** Exports SHA-256 checksummed manifests, candid failure post-mortems, and `runnable_agent/` packages.
7. **ChatGPT-Style `Orchestrator Dark` Workspace:** Next.js 15 App Router UI featuring all 15 Stitch-derived screens (`New Agent`, `Clarification`, `Requirements Review`, `Factory Build Progress`, `My Agents`, `Knowledge Base + Inspector`, `Evaluations + Inspector`, `Agent Playground + Evidence Inspector`, `Quality Reports + Audit Inspector`, `Advanced Reviewer Blueprint & Optimization`).

---

## Measured End-to-End Inference Evidence

| Run / Benchmark | Provider & Model | Execution Mode | Calls / Tokens | Dev -> Held-Out | Verdict |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Demo A** (`demo_a_hr_policy`) | Local Ollama (`llama3.2:3b`) | Demo Baseline | Persisted | `91.0%` -> `48.0%` | `needs_human_review` |
| **Demo B** (`demo_b_maritime_spares`) | Local Ollama (`llama3.2:3b`) | Demo Baseline | Persisted | `89.5%` -> `56.0%` | `needs_human_review` |
| **Demo C** (`demo_c_healthcare_clinic`) | Local Ollama (`llama3.2:3b`) | Demo Baseline | Persisted | `93.3%` -> `60.0%` | `needs_human_review` |
| **Phase 10 College Placement** (`college_placement_nemotron_1795616971`) | `nemotron` (`nvidia/nemotron-3.5-lightning-30b-a3b`) | `model_assisted` (`fallback_used: false`) | `64` calls (`94,663` in / `20,175` out) | `76.5%` -> `60.0%` | `needs_human_review` |
| **Phase 11 Recruiter Journey** (`college_placement_p11_1795692589`) | `nemotron` (`nvidia/nemotron-3.5-lightning-30b-a3b`) | `model_assisted` (`fallback_used: false`) | `101` calls (`136,280` in / `27,503` out) | `37.5% -> 81.2%` / `80.0%` | `conditional_approval` |

---

## Quick Start (Local Development or Containerized)

### Option A: Local Startup (Python 3.11 + Node 20)

```bash
# 1. Create & activate Python environment, install dependencies
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

# 2. Configure environment (copy .env.example -> .env; add NVIDIA_API_KEY for Nemotron, or use local Ollama)
cp .env.example .env

# 3. Install frontend dependencies
cd web && npm install && cd ..

# 4. Start FastAPI backend (:8000) & Next.js frontend (:3000)
uvicorn forge.api.app:app --host 127.0.0.1 --port 8000
cd web && npm run dev -- -p 3000
```

### Option B: Containerized Deployment (`docker compose`)

```bash
cp .env.example .env
# Set NVIDIA_API_KEY and optional FORGE_API_TOKEN inside .env (kept server-side)
docker compose up --build -d
```

Open **`http://localhost:3000`** (`FastAPI docs: http://127.0.0.1:8000/docs`).

### Option C: Unattended Factory CLI & Standalone `runnable_agent`
```bash
# Unattended factory run (hosted NVIDIA Nemotron or local Ollama)
python -m forge.cli run --brief "Build a policy assistant..." --corpus ./docs --provider nemotron

# Execute a synthesized standalone agent bundle directly
python artifacts/demonstrations/demo_a_hr_policy/runnable_agent/run_agent.py --query "What is the annual leave policy?"
```

### NVIDIA Nemotron Provider Setup
Set `NVIDIA_API_KEY=<your-key>` and `FORGE_LLM_PROVIDER=nemotron` in `.env` (default model: `nvidia/nemotron-3.5-lightning-30b-a3b`). Never commit `.env` or expose keys to `NEXT_PUBLIC_*`.

---

## Known Limitations
- **Lexical Retrieval**: BM25 (`k1=1.5`, `b=0.75`) excels at exact terminology but does not perform dense semantic embedding search.
- **Refusal Sensitivity**: Strict `GroundabilityGuard` rules may refuse edge-case queries when corpus coverage is partial (see `LIMITATIONS.md`).
- **Single-Instance SQLite**: Designed for single-node WAL-backed SQLite (`forge.db`); horizontal multi-replica scaling is out of scope.

---

## Automated Verification Commands

```bash
# 1. Offline regression suite (isolated from live LLM & browser tests)
pytest -m "not live_llm and not browser_e2e" -q --timeout=60

# 2. Persistence, recovery & security suites
pytest tests/test_api_persistence.py tests/test_api_security.py tests/test_deployment_config.py -v --timeout=60

# 3. Frontend static build checks
cd web && npx tsc --noEmit && npm run lint && npm run build && cd ..

# 4. Browser E2E checks across 390px / 768px / 1024px / 1440px (after restarting fresh UI server)
pytest -m browser_e2e -v --timeout=180

# 5. Historical demonstration checksum reconciliation & secret scan
pytest tests/test_audit_verification.py tests/test_demonstrations.py -v --timeout=60
python scripts/scan_secrets.py
```

---

## Key Documentation Index
1. **[ARCHITECTURE.md](ARCHITECTURE.md)** — Backend persistence, security layer, factory stages, and Next.js workspace shell.
2. **[SECURITY.md](SECURITY.md)** — Auth isolation (`FORGE_API_TOKEN`), rate limits, CORS, upload bounds, AST/path guards, and secret scrubbing.
3. **[LIMITATIONS.md](LIMITATIONS.md)** — Candid boundaries, including BM25 constraints and the Phase 11 CGPA `GroundabilityGuard` refusal case.
4. **[REVIEWER_GUIDE.md](REVIEWER_GUIDE.md)** — Step-by-step evaluator walkthrough across local and Docker setups.
5. **[EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md)** & **[REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md)**.
