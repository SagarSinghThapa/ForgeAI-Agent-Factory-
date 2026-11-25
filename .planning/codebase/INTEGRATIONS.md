# External & Internal Integrations

**Mapped:** 2026-11-25

---

## 1. LLM Provider Contract (`forge/core/llm/base.py`)

- **`BaseLLMClient` (ABC):**
  - `async def complete(prompt, system_prompt=None, temperature=0.0, max_tokens=2048) -> str`
  - `async def check_health() -> ProviderHealthReport`
  - `async def complete_structured(prompt, schema, system_prompt=None, temperature=0.0, max_retries=2) -> T` (JSON extraction via `extract_json_payload` + Pydantic validation)
  - `def generate(...) -> str` (synchronous bridge; spawns `ThreadPoolExecutor(max_workers=1)` and blocks via `.result()` when inside a running asyncio loop)
- **Provider Resolution (`forge/core/llm/factory.py`):**
  - `get_active_llm_client(preferred_model=None)` probes `127.0.0.1:11434/api/tags` first, falls back to `NVIDIANemotronClient()` if `settings.nvidia_api_key` is set, else returns `None`.
  - **Gap:** Does not accept explicit `model_provider` selection (`ollama` vs `nemotron` vs `gemini`) from API run requests, and is currently wired only into `forge/api/routes/chat.py`, not `forge/api/manager.py`.

---

## 2. Hosted & Local Model Endpoints

### NVIDIA Nemotron (`forge/core/llm/nemotron.py`)
- **Endpoints:** `GET {base_url}/models` (`check_health`) and `POST {base_url}/chat/completions` (`complete`).
- **Auth:** Bearer token via `settings.nvidia_api_key` (`.env` / `NVIDIA_API_KEY`).
- **Error Mapping:** Maps 401 -> `ProviderConnectionError`, 429 -> `ProviderRateLimitError`, 4xx/5xx -> `LLMProviderError`, timeouts -> `ProviderTimeoutError`.
- **Reasoning-Model Integration Hazard:** Live NVIDIA reasoning models (`nvidia/nemotron-3.5-lightning-30b-a3b`, verified via `debug_nemotron_raw.py` inspect) consume output token budgets on `message.reasoning_content`; small `max_tokens` (e.g., `64`) leaves `message.content` empty. Also lacks bounded retry/backoff on transient 429/5xx responses.

### Local Ollama (`forge/core/llm/ollama.py`)
- **Endpoints:** `GET {root_url}/api/tags` and `POST {root_url}/api/chat` (`stream: False`).
- **Timeout:** `settings.ollama_timeout_seconds` (`120.0s`).

---

## 3. FastAPI <-> Next.js Boundary

- **CORS (`forge/api/app.py`):** Allows `http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:3001`, `http://127.0.0.1:3001`.
- **API Endpoints (`forge/api/routes/`):**
  - `GET /api/health` -> service status
  - `GET /api/runs`, `POST /api/runs`, `GET /api/runs/{run_id}`, `POST /api/runs/{run_id}/resume` (`runs.py`)
  - `GET /api/runs/{run_id}/manifest|groundability|agent|evaluation|report|artifacts` (`artifacts.py`)
  - `POST /api/runs/{run_id}/chat` (`chat.py`) -> cached `AgentRunner` per `run_id`
- **Frontend Selection Contract (`web/src/components/runs/run-launcher.tsx`):**
  - Posts `FormData` with `brief`, `run_id`, `model_provider` (currently hardcoded `"ollama"`), `model_name`, `max_iterations`, `min_eval_cases`, and `files[]`.

---

## 4. Safe Tool Gateway & Registry (`forge/tools/`)

- **`MCPGateway` (`forge/tools/gateway.py`):** Central dispatcher enforcing Pydantic input schemas, payload limits, and execution timeouts.
- **Registered Tools (`forge/tools/registry/`):**
  - `calculator` (`calculator.py`): Safe AST math evaluator.
  - `csv_lookup` (`csv_lookup.py`): Tabular CSV search bound to `allowed_root` via `resolve_safe_path`.
  - `current_datetime` (`current_date.py`): Local/UTC timestamp tool.
  - `public_weather_api` (`weather.py`): Keyless Open-Meteo HTTP lookup.
- **Policy Enforcement:** `ToolAttachmentGuard` (`forge/tools/attachment_guard.py`) blocks unjustified tools at generation time; `AgentRunner.allowed_tools` (`forge/runner/runner.py`) enforces allowlists at runtime.
