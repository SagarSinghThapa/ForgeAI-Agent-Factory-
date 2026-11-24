# ForgeAI — The Agent That Builds Agents

> **OceanAI Recruitment Submission — Junior GenAI Engineer (Campus 2026)**  
> **Autonomous Multi-Agent Factory, Verification Engine & Reviewer Dashboard**  
> Strict Zero-Mock Policy • 100% Standalone & Reproducible • Zero Cloud API Keys Required

---

## Executive Overview

**ForgeAI** is an autonomous, domain-agnostic agent factory that transforms a previously unseen single-paragraph requirements brief and an unindexed document corpus into an enterprise-grade, grounded, and verified AI agent. 

Unlike conventional prompt-engineering wrappers or human-in-the-loop development environments, ForgeAI operates as a **closed-loop autonomous engineering system**:
1. **Ingests & Indexes** arbitrary document formats (`.txt`, `.md`, `.csv`, `.pdf`, `.json`) into a low-latency BM25 lexical search index.
2. **Inspects & Clarifies Requirements** autonomously via an adaptive intake interviewer with conservative defaults in unattended mode.
3. **Assesses Groundability** before generating code, partitioning candidate capabilities into *supported*, *partially supported*, and *unsupported* refusal boundaries.
4. **Synthesizes a Declarative Agent Blueprint** governed by strict Pydantic schemas, an application-enforced safe tool registry, and explicit refusal protocols.
5. **Generates an Isolated Evaluation Suite** of at least 20 rich test cases across 7 distinct categories (Single-Doc Fact, Multi-Fact, Cross-Doc, Ambiguous, Unsupported, Refusal, and Tool-Use).
6. **Executes & Optimizes** development cases through a closed-loop critic-optimizer with diagnostic failure classification and surgical prompt patching (maximum 3 iterations).
7. **Validates Generalization** against a strictly sequestered 25% held-out test partition with zero optimizer leakage.
8. **Produces Self-Contained Deployment Packages** including standalone executable bundles (`runnable_agent/run.py`), cryptographic manifests with SHA-256 checksums, and honest quality scorecards.
9. **Delivers an Enterprise Reviewer UI** built with Next.js App Router, React 19, Tailwind CSS, and a high-performance FastAPI backend.

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          NEXT.JS REVIEWER DASHBOARD                         │
│  Fleet History  •  Control Room  •  Groundability  •  Evaluation  •  Chat   │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ REST API (:8000)
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                            FASTAPI BACKEND CORE                             │
│   /api/runs      /api/runs/{id}/status      /api/runs/{id}/chat (Live Turn) │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    FORGEAI AUTONOMOUS FACTORY ENGINE                        │
│                                                                             │
│  Stage 1: Document Ingestion & BM25 Indexing                                │
│  Stage 2: Intake Interviewer & Structured Requirements                      │
│  Stage 3: Groundability Analyzer & Refusal Boundary Extractor               │
│  Stage 4: Declarative Agent Synthesizer & Tool Permission Guard             │
│  Stage 5: Autonomous Evaluation Dataset Generator (7 Categories, 75/25)     │
│  Stage 6: Baseline Evaluation Execution & Deterministic Hybrid Judge        │
│  Stage 7: Closed-Loop Critic Optimizer (Surgical Patching, <= 3 Iterations) │
│  Stage 8: Held-Out Test Set Validation (Strict Sequestration)               │
│  Stage 9: Quality Reporting, Forensic Memos & Standalone Bundle Export     │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                       PERSISTED ARTIFACT DEPOSITORIES                       │
│  artifacts/demonstrations/demo_a_hr_policy/                                 │
│  artifacts/demonstrations/demo_b_maritime_spares/                           │
│  artifacts/runs/{run_id}/                                                   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Quick Start (3-Step Launch)

ForgeAI requires **zero cloud API keys**. Inference executes through local [Ollama](https://ollama.com/) (`llama3.2:3b`) with deterministic fallback.

### 1. Prerequisites & Environment Setup

```bash
# Clone the repository
git clone https://github.com/oceanai-submissions/forgeai.git
cd forgeai

# Create and activate Python virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# Install Python backend dependencies
pip install -r requirements.txt
pip install python-multipart

# Install Next.js frontend dependencies
cd web
npm install
cd ..
```

### 2. Launch FastAPI Backend Core

```bash
# Start FastAPI backend on port 8000
python -m uvicorn forge.api.app:app --host 0.0.0.0 --port 8000 --reload
```
*API Swagger Documentation is available at: [http://localhost:8000/docs](http://localhost:8000/docs)*

### 3. Launch Next.js Enterprise Reviewer UI

```bash
# Start Next.js development server on port 3000
cd web
npm run dev
```
*Access the Reviewer Dashboard at: [http://localhost:3000](http://localhost:3000)*

---

## Running the Automated Test Suite

ForgeAI includes an exhaustive test suite with **21 Phase 6 integration tests** and **169 complete regression tests**:

```bash
# Run demonstration forensic audit & scoring reconciliation
python scripts/audit_demonstrations.py

# Run submission environment integrity check
python scripts/check_environment.py

# Run API and frontend integration tests
pytest tests/test_audit_verification.py tests/test_api_endpoints.py tests/test_frontend_integration.py -v

# Run full end-to-end regression pass
pytest -v
```

---

## Mandatory Demonstration Packages

The recruitment assignment requires two complete demonstration packages:

| Demonstration Package | Target Domain | Development Pass Rate | Held-Out Pass Rate | Readiness Verdict | Key Artifacts |
|:---|:---|:---:|:---:|:---:|:---|
| **Demonstration A** | Internal HR & Benefits Policy | **91.0%** (71/78) | **48.0%** (12/25) | `NEEDS_HUMAN_REVIEW` | [`demo_a_hr_policy/`](artifacts/demonstrations/demo_a_hr_policy/) |
| **Demonstration B** | Maritime Vessel Spare Parts | **89.5%** (68/76) | **56.0%** (14/25) | `NEEDS_HUMAN_REVIEW` | [`demo_b_maritime_spares/`](artifacts/demonstrations/demo_b_maritime_spares/) |

Both packages contain all 19 required artifacts, complete audit memos (`AUDIT_MEMO.md`), and standalone runnable agent bundles (`runnable_agent/run.py`).

---

## Key Documentation Index

1. **[ARCHITECTURE.md](ARCHITECTURE.md)**: Deep technical architecture blueprint covering ingestion, safety guards, hybrid judge, optimizer, and the Next.js/FastAPI stack.
2. **[EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md)**: Complete 7-category evaluation taxonomy, deterministic veto rules, 75/25 split isolation, and failure definitions.
3. **[LIMITATIONS.md](LIMITATIONS.md)**: Candid disclosures on local 3B model trade-offs, BM25 exact keyword dependence, and out-of-corpus refusal dynamics.
4. **[REVIEWER_GUIDE.md](REVIEWER_GUIDE.md)**: Step-by-step evaluator instructions for inspecting demonstrations, running the UI, and verifying unseen briefs.
5. **[REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md)**: Matrix mapping all 36 OceanAI requirements to code, tests, and committed artifacts.
6. **[SECURITY.md](SECURITY.md)**: Formal security audit covering path traversal sanitization, AST calculator sandboxing, SSRF guards, and secret scrubbing.
