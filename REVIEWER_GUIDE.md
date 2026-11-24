# OceanAI Technical Reviewer & Evaluator Walkthrough Guide

> **Quick-Start & Verification Manual for Technical Hiring Evaluators**  
> OceanAI Junior GenAI Engineer Campus Recruitment 2026

---

## 1. Quick Verification Commands

Evaluate the submission end-to-end using the following automated commands:

```bash
# 1. Verify environment integrity, zero API keys, and model readiness:
python scripts/check_environment.py

# 2. Run the forensic demonstration audit verifying exact math & checksums:
python scripts/audit_demonstrations.py

# 3. Run the simulated OceanAI recruitment acceptance test against an unseen 4th domain:
python scripts/verify_submission.py

# 4. Run the complete unit and integration test suite:
pytest -v
```

---

## 2. Reviewing the Demonstration Packages

Both required demonstration packages are committed under `artifacts/demonstrations/`:

### Demonstration A: HR & Benefits Policy
- **Path**: [`artifacts/demonstrations/demo_a_hr_policy/`](artifacts/demonstrations/demo_a_hr_policy/)
- **Forensic Audit Memo**: [`artifacts/demonstrations/demo_a_hr_policy/AUDIT_MEMO.md`](artifacts/demonstrations/demo_a_hr_policy/AUDIT_MEMO.md)
- **Standalone Runnable Bundle**: [`artifacts/demonstrations/demo_a_hr_policy/runnable_agent/run.py`](artifacts/demonstrations/demo_a_hr_policy/runnable_agent/run.py)
- **Direct Test Command**:
  ```bash
  python -c "
  import asyncio
  from pathlib import Path
  from forge.generator.models import AgentDefinition
  from forge.ingestion.indexer import BM25Index
  from forge.retrieval.hybrid import HybridRetriever
  from forge.runner.runner import AgentRunner
  from forge.tools.gateway import MCPGateway

  async def test():
      base = Path('artifacts/demonstrations/demo_a_hr_policy/runnable_agent')
      agent_def = AgentDefinition.load(base / 'agent_definition.json')
      index = BM25Index.load(base / 'index.json')
      runner = AgentRunner(agent_def=agent_def, retriever=HybridRetriever(index=index), gateway=MCPGateway())
      trace = await runner.run_turn('What is the annual leave allowance for full-time employees?')
      print('Response:', trace.response.response[:200])
      print('Citations:', len(trace.response.citations))

  asyncio.run(test())
  "
  ```

### Demonstration B: Maritime Spare Parts
- **Path**: [`artifacts/demonstrations/demo_b_maritime_spares/`](artifacts/demonstrations/demo_b_maritime_spares/)
- **Forensic Audit Memo**: [`artifacts/demonstrations/demo_b_maritime_spares/AUDIT_MEMO.md`](artifacts/demonstrations/demo_b_maritime_spares/AUDIT_MEMO.md)
- **Standalone Runnable Bundle**: [`artifacts/demonstrations/demo_b_maritime_spares/runnable_agent/run.py`](artifacts/demonstrations/demo_b_maritime_spares/runnable_agent/run.py)

---

## 3. Launching the Web Reviewer UI

1. **Terminal 1 — FastAPI REST API Server**:
   ```bash
   python -m uvicorn forge.api.app:app --host 0.0.0.0 --port 8000 --reload
   ```
2. **Terminal 2 — Next.js Enterprise Reviewer Frontend**:
   ```bash
   cd web
   npm run dev
   ```
3. Open your browser at: **`http://localhost:3000`**

### Navigating the Reviewer Dashboard:
- **Fleet History**: Review both demonstration packages with real pass rates and artifact counts.
- **Control Room**: Live 9-stage pipeline execution progress and telemetry.
- **Groundability**: Interactive breakdown of supported topics vs mandatory refusal boundaries.
- **Agent Blueprint**: Synthesized system prompt, attached safe tools, and raw JSON viewer.
- **Evaluation Suite**: Comparative scorecard (75% development vs 25% held-out) with 7-category filter and side-by-side trace inspector.
- **Quality Reports**: Read the full Markdown evaluation memos and forensic audit reports.
- **Live Bridge Chat**: Chat with the synthesized agent in real time, inspecting live citations and testing refusal boundaries.
