# Technology Stack

**Project:** ForgeAI — Autonomous Multi-Agent Factory Engine (`forge-ai` v0.1.0)
**Domain:** OceanAI Junior GenAI Engineer Campus Recruitment Assignment ("The Agent That Builds Agents")
**Mapped:** 2026-11-25 (Production-Readiness Milestone Baseline)

---

## 1. Backend Runtime & Dependencies (`pyproject.toml`)

- **Language:** Python `>=3.11` (verified active runtime: Python `3.11.9` in `.venv`)
- **Web Framework & ASGI Server:** `fastapi>=0.111.0`, `uvicorn>=0.30.0`
- **Data Validation & Config:** `pydantic>=2.7.0`, `pydantic-settings>=2.3.0` (`Settings` loading `.env` in `forge/core/config.py`)
- **Async HTTP Client:** `httpx>=0.27.0` (used by `OllamaClient`, `NVIDIANemotronClient`, `PublicWeatherAPITool`)
- **Document Parsing:** `pypdf>=4.2.0`, `python-docx>=1.1.2`, stdlib `csv` / open text readers
- **Schema / Numeric / Config Formats:** `jsonschema>=4.22.0`, `numpy>=1.26.0`, `pyyaml>=6.0.1`
- **Testing & Browser Automation:** `pytest>=8.2.0` (`9.2.0` installed), `pytest-asyncio>=0.23.0` (`asyncio_mode = "auto"`), `pytest-cov>=5.0.0`, `pytest-timeout`, `playwright`

---

## 2. Frontend Stack (`web/package.json`)

- **Framework:** `next` `^15.0.3` (`15.5.29` resolved), `react` `^19.0.0`, `react-dom` `^19.0.0`
- **Language:** TypeScript `^5.6.3` (`npx tsc --noEmit`)
- **Styling & Icons:** `tailwindcss` `^3.4.14`, `postcss` `^8.4.47`, `clsx` `^2.1.1`, `tailwind-merge` `^2.5.4`, `lucide-react` `^0.460.0`
- **Linting:** `eslint` `^8.57.1` with `eslint-config-next` `^15.0.3` (Flat ESLint 9 deliberately avoided due to Next 15 plugin incompatibility)
- **API Communication:** Browser `fetch()` wrapper in `web/src/lib/api.ts` targeting `NEXT_PUBLIC_API_URL || "http://localhost:8000/api"`

---

## 3. Retrieval, Storage & Persistence

- **Lexical Indexing & Search:** Pure-Python `BM25Index` (`forge/ingestion/indexer.py`) wrapped by `HybridRetriever` (`forge/retrieval/hybrid.py`) with corpus-derived `QueryExpander` (`forge/retrieval/expansion.py`) and negation/prohibition polarity classification.
- **Persistence Format:** Filesystem-backed JSON, Markdown, and SHA-256 artifact bundles under `artifacts/demonstrations/` (immutable reference demos) and `artifacts/runs/` (user-launched runs). `Settings.database_url` defaults to `sqlite:///./forge.db`, though runtime execution state is persisted in JSON manifests, `run_status.json`, and `checkpoints/stage_*.json`.

---

## 4. LLM Inference Providers (`forge/core/llm/`)

| Provider | Client Class | Transport | Configured Default Model | Status / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Local Ollama** | `OllamaClient` (`forge/core/llm/ollama.py`) | `httpx.AsyncClient` to `http://127.0.0.1:11434/api/chat` | `llama3.1:latest` (installed locally: `llama3.2:3b`) | Active on CPU (~50–70s/turn for `llama3.2:3b`). Rewrites `localhost` to `127.0.0.1`. |
| **NVIDIA Nemotron** | `NVIDIANemotronClient` (`forge/core/llm/nemotron.py`) | `httpx.AsyncClient` to `https://integrate.api.nvidia.com/v1/chat/completions` | `nvidia/llama-3.1-nemotron-70b-instruct` | Default model ID absent from live `/v1/models` catalog; active NVIDIA reasoning models (e.g. `nvidia/nemotron-3.5-lightning-30b-a3b`) emit `reasoning_content` before `content`. |
| **Google Gemini** | *Not implemented* | N/A | N/A | Candidate optional hosted provider implementing `BaseLLMClient`. |
