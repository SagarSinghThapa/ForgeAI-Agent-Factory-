import time
from typing import Optional
import httpx

from forge.core.config import settings
from forge.core.llm.base import (
    BaseLLMClient,
    ProviderHealthReport,
    ProviderStatus,
    ProviderConnectionError,
    ProviderTimeoutError,
    LLMProviderError,
)
from forge.core.logging import StructuredLogger

logger = StructuredLogger("ollama-client")


class OllamaClient(BaseLLMClient):
    """Client for local Ollama instances. Strictly reports genuine status."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        # If /v1 is at the end, the root is parent
        self.root_url = self.base_url[:-3] if self.base_url.endswith("/v1") else self.base_url
        if self.root_url.startswith("http://localhost:"):
            self.root_url = self.root_url.replace("http://localhost:", "http://127.0.0.1:")
        self.model = model or settings.ollama_model
        self.timeout = timeout or settings.ollama_timeout_seconds
        self._init_telemetry("ollama", self.model)

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        url = f"{self.root_url}/api/chat"
        start_time = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            if response.status_code == 404:
                raise ProviderConnectionError(
                    f"Model '{self.model}' not found in local Ollama. Run 'ollama pull {self.model}'."
                )
            elif response.status_code >= 400:
                raise LLMProviderError(f"Ollama error (HTTP {response.status_code}): {response.text}")

            data = response.json()
            message = data.get("message", {})
            content = message.get("content", "")
            self._record_telemetry(
                latency_ms=elapsed_ms,
                retries=0,
                prompt_tokens=data.get("prompt_eval_count"),
                completion_tokens=data.get("eval_count"),
            )
            logger.debug(f"Ollama completion returned in {elapsed_ms:.1f}ms")
            return content

        except httpx.ConnectError as e:
            raise ProviderConnectionError(
                f"Cannot connect to local Ollama daemon at {self.root_url}. Ensure 'ollama serve' is running: {e}"
            )
        except httpx.TimeoutException as e:
            raise ProviderTimeoutError(f"Local Ollama inference timed out after {self.timeout}s: {e}")
        except Exception as e:
            if isinstance(e, (LLMProviderError, ProviderTimeoutError)):
                raise
            raise LLMProviderError(f"Unexpected Ollama error: {e}")

    async def check_health(self) -> ProviderHealthReport:
        """Probe local Ollama daemon without assumptions."""
        url = f"{self.root_url}/api/tags"
        start_time = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url)

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name") for m in data.get("models", []) if "name" in m]
                model_exists = any(self.model in m or m.startswith(self.model.split(":")[0]) for m in models)
                status = ProviderStatus.ONLINE if model_exists else ProviderStatus.MODEL_NOT_FOUND
                error_detail = None if model_exists else f"Configured model '{self.model}' not found in local Ollama models."

                return ProviderHealthReport(
                    provider_name="Local Ollama",
                    configured_model=self.model,
                    endpoint=self.root_url,
                    status=status,
                    latency_ms=elapsed_ms,
                    available_models=models,
                    error_detail=error_detail,
                )
            else:
                return ProviderHealthReport(
                    provider_name="Local Ollama",
                    configured_model=self.model,
                    endpoint=self.root_url,
                    status=ProviderStatus.ERROR,
                    error_detail=f"HTTP {resp.status_code}: {resp.text}",
                )
        except httpx.ConnectError:
            return ProviderHealthReport(
                provider_name="Local Ollama",
                configured_model=self.model,
                endpoint=self.root_url,
                status=ProviderStatus.OFFLINE,
                error_detail="Connection refused. Ollama service daemon is not running on localhost:11434.",
            )
        except Exception as e:
            return ProviderHealthReport(
                provider_name="Local Ollama",
                configured_model=self.model,
                endpoint=self.root_url,
                status=ProviderStatus.OFFLINE,
                error_detail=str(e),
            )
