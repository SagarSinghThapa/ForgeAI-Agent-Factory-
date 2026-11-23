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
    ProviderRateLimitError,
    LLMProviderError,
)
from forge.core.logging import StructuredLogger

logger = StructuredLogger("nemotron-client")


class NVIDIANemotronClient(BaseLLMClient):
    """Client for hosted NVIDIA Nemotron models via OpenAI-compatible endpoints."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self.api_key = settings.nvidia_api_key if api_key is None else api_key
        self.base_url = (base_url or settings.nvidia_base_url).rstrip("/")
        self.model = model or settings.nvidia_model
        self.timeout = timeout or settings.nvidia_timeout_seconds

    def _get_headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        if not self.api_key:
            raise ProviderConnectionError(
                "NVIDIA_API_KEY is not configured. Set NVIDIA_API_KEY in .env or environment."
            )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        url = f"{self.base_url}/chat/completions"
        start_time = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=self._get_headers(), json=payload)

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            if response.status_code == 401:
                raise ProviderConnectionError("NVIDIA API authentication failed: Invalid or expired API key.")
            elif response.status_code == 429:
                raise ProviderRateLimitError("NVIDIA API rate limit exceeded (HTTP 429).")
            elif response.status_code >= 400:
                raise LLMProviderError(f"NVIDIA API error (HTTP {response.status_code}): {response.text}")

            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise LLMProviderError("NVIDIA API returned empty choices list.")

            content = choices[0].get("message", {}).get("content", "")
            logger.debug(f"Nemotron completion returned in {elapsed_ms:.1f}ms")
            return content

        except httpx.TimeoutException as e:
            raise ProviderTimeoutError(f"NVIDIA API request timed out after {self.timeout}s: {e}")
        except httpx.ConnectError as e:
            raise ProviderConnectionError(f"Failed to connect to NVIDIA API at {self.base_url}: {e}")
        except Exception as e:
            if isinstance(e, (LLMProviderError, ProviderTimeoutError)):
                raise
            raise LLMProviderError(f"Unexpected NVIDIA API error: {e}")

    async def check_health(self) -> ProviderHealthReport:
        if not self.api_key:
            return ProviderHealthReport(
                provider_name="NVIDIA Nemotron",
                configured_model=self.model,
                endpoint=self.base_url,
                status=ProviderStatus.ERROR,
                error_detail="NVIDIA_API_KEY is not configured",
            )

        start_time = time.perf_counter()
        url = f"{self.base_url}/models"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=self._get_headers())

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("id") for m in data.get("data", []) if "id" in m]
                status = ProviderStatus.ONLINE if (not models or self.model in models or any(self.model in m for m in models)) else ProviderStatus.MODEL_NOT_FOUND
                return ProviderHealthReport(
                    provider_name="NVIDIA Nemotron",
                    configured_model=self.model,
                    endpoint=self.base_url,
                    status=status,
                    latency_ms=elapsed_ms,
                    available_models=models[:10],
                )
            elif resp.status_code == 401:
                return ProviderHealthReport(
                    provider_name="NVIDIA Nemotron",
                    configured_model=self.model,
                    endpoint=self.base_url,
                    status=ProviderStatus.ERROR,
                    error_detail="Authentication failed (HTTP 401): Invalid NVIDIA_API_KEY",
                )
            else:
                return ProviderHealthReport(
                    provider_name="NVIDIA Nemotron",
                    configured_model=self.model,
                    endpoint=self.base_url,
                    status=ProviderStatus.ERROR,
                    error_detail=f"HTTP {resp.status_code}: {resp.text}",
                )
        except Exception as e:
            return ProviderHealthReport(
                provider_name="NVIDIA Nemotron",
                configured_model=self.model,
                endpoint=self.base_url,
                status=ProviderStatus.OFFLINE,
                error_detail=str(e),
            )
