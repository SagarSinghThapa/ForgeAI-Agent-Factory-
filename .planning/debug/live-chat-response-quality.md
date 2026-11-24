---
status: diagnosed
trigger: "Investigate the real ForgeAI Live Bridge Chat behavior: 1. Raw document excerpts instead of concise conversational answers, 2. 0.00s latency displayed, 3. '1 Issue' overlay."
created: "2026-11-24T23:35:00Z"
updated: "2026-11-24T23:35:00Z"
---

# Debug Session: live-chat-response-quality

## Symptoms
1. **Raw Document Excerpts**: In Live Bridge Chat, queries like "What is the annual leave allowance for full-time employees?" return raw dump format: `According to annual_leave_policy.txt: # SYNTHETIC DATASET — FORGEAI DEMONSTRATION # Document: Annual Leave & Absence Policy...` instead of a concise, conversational answer.
2. **0.00s Latency**: Chat messages display `0.00s` latency in the UI.
3. **1 Issue Next.js Development Overlay**: User screenshot shows Next.js dev overlay indicator `1 Issue` during development.

## Trace Analysis & Root Cause Findings

### 1. Root Cause of Raw Document Excerpt & 0.00s Latency:
- **Trace**:
  - In `forge/api/routes/chat.py` at `_get_or_create_runner(run_id, run_dir)`:
    ```python
    runner = AgentRunner(
        agent_def=agent_def,
        retriever=retriever,
        gateway=gateway,
        # llm_client is NOT passed! Defaults to None
    )
    ```
  - In `forge/runner/runner.py`:
    ```python
    if self.llm_client:
        try:
            agent_resp = await self._synthesize_response_llm(...)
        except Exception as exc:
            agent_resp = self._synthesize_response_fallback(...)
    else:
        agent_resp = self._synthesize_response_fallback(...)
    ```
  - Because `llm_client` was never provided to `AgentRunner` in the FastAPI chat endpoint, **it never invoked Ollama inference**!
  - It immediately fell back to `_synthesize_response_fallback()`, which explicitly prefixes:
    `response_body = f"According to {top_chunk.metadata.source_filename}{loc_str}: {top_chunk.content}{tool_addendum}"`
  - And because fallback execution takes less than 1 millisecond (~0.62ms), `latency_ms` is ~0.62ms.
  - In `web/src/components/chat/agent-chat-pane.tsx`:
    `{(msg.latency_ms / 1000).toFixed(2)}s`
    `0.62 / 1000 = 0.00062s`, which rounds to `0.00s`!

### 2. Provider Configuration & Auto-Detection:
- In `forge/core/config.py`:
  - `llm_provider` defaults to `nemotron`, but without an NVIDIA key, Nemotron is unreachable.
  - `ollama_model` defaults to `llama3.1:latest`, but the locally available model is `llama3.2:3b`.
- We need an intelligent, robust provider resolver in `forge/core/llm/factory.py` (or `forge/core/llm/__init__.py`):
  - If local Ollama is reachable and has models installed (e.g. `llama3.2:3b`), initialize `OllamaClient` with the available model.
  - If Nemotron API key is set and reachable, use `NVIDIANemotronClient`.
  - Pass this client into `AgentRunner` in `forge/api/routes/chat.py` so real Ollama inference runs when available!
  - Ensure `agent-chat-pane.tsx` displays precise latency when latency is under 1 second (e.g., `<0.01s` or formatted milliseconds/decimals, or authentic multi-second latency when Ollama runs).

### 3. Next.js Development Overlay:
- The `1 Issue` overlay occurred previously when a stale Next.js instance on port 3001 had caught the React 19 child exception before commit `e7826bd`.
- Stale process was identified and stopped. Fresh port 3000 verified with 0 issues in Next.js portal.
