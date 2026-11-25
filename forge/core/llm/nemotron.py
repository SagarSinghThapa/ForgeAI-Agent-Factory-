import asyncio
import random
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
    ProviderSchemaError,
    LLMProviderError,
)
from forge.core.logging import StructuredLogger, scrub_secrets

logger = StructuredLogger("nemotron-client")


class NVIDIANemotronClient(BaseLLMClient):
    """Client for hosted NVIDIA Nemotron models via OpenAI-compatible endpoints."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
        reasoning_min_tokens: Optional[int] = None,
        max_retries: int = 2,
        retry_base_delay: float = 1.0,
        max_retry_delay: float = 10.0,
    ):
        self.api_key = settings.nvidia_api_key if api_key is None else api_key
        self.base_url = (base_url or settings.nvidia_base_url).rstrip("/")
        self.model = model or settings.nvidia_model
        self.timeout = timeout or settings.nvidia_timeout_seconds
        self.reasoning_min_tokens = (
            settings.nvidia_reasoning_min_tokens
            if reasoning_min_tokens is None
            else max(1, reasoning_min_tokens)
        )
        self.max_retries = max(0, max_retries)
        self.retry_base_delay = max(0.0, retry_base_delay)
        self.max_retry_delay = max(0.0, max_retry_delay)
        self._init_telemetry("nemotron", self.model)

    def _compute_retry_delay(self, attempt: int, retry_after_header: Optional[str] = None) -> float:
        """Compute bounded exponential backoff with jitter, honoring Retry-After when present."""
        if retry_after_header is not None:
            try:
                parsed = float(str(retry_after_header).strip())
                if parsed >= 0:
                    return min(self.max_retry_delay, parsed)
            except (TypeError, ValueError):
                pass
        if self.retry_base_delay <= 0.0:
            return 0.0
        base = self.retry_base_delay * (2 ** attempt)
        jitter = random.uniform(0.0, 0.25 * self.retry_base_delay)
        return min(self.max_retry_delay, base + jitter)

    def _get_headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _build_payload(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_tokens: int,
        disable_thinking: bool,
    ) -> dict:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        effective_max_tokens = (
            max(max_tokens, 1024)
            if disable_thinking
            else max(max_tokens, self.reasoning_min_tokens)
        )
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": effective_max_tokens,
        }
        if disable_thinking:
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        return payload

    def _extract_valid_content(self, data: dict) -> str:
        choices = data.get("choices", [])
        if not choices:
            raise ProviderSchemaError("NVIDIA API returned empty choices list.")

        choice0 = choices[0] or {}
        finish_reason = choice0.get("finish_reason")
        message = choice0.get("message") or {}
        content = message.get("content")
        reasoning_content = message.get("reasoning_content") or message.get("reasoning") or ""

        if not isinstance(content, str) or not content.strip():
            usage = data.get("usage") or {}
            reasoning_tokens = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
            if finish_reason == "length" or reasoning_content:
                raise ProviderSchemaError(
                    "NVIDIA API returned empty content after reasoning-token budget exhaustion "
                    f"(finish_reason={finish_reason}, reasoning_tokens={reasoning_tokens})."
                )
            raise ProviderSchemaError(
                f"NVIDIA API returned empty or whitespace-only content (finish_reason={finish_reason})."
            )

        return content

    async def _complete_with_mode(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        disable_thinking: bool = False,
    ) -> str:
        if not self.api_key or not str(self.api_key).strip():
            raise ProviderConnectionError(
                "NVIDIA_API_KEY is not configured. Set NVIDIA_API_KEY in .env or environment."
            )

        effective_disable_thinking = disable_thinking or any(
            marker in f"{system_prompt or ''}\n{prompt}".lower()
            for marker in ("return json", "valid json", "json format", "json object", "json array")
        )
        payload = self._build_payload(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            disable_thinking=effective_disable_thinking,
        )
        url = f"{self.base_url}/chat/completions"
        start_time = time.perf_counter()
        last_exc: Optional[Exception] = None

        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, headers=self._get_headers(), json=payload)

                    if (
                        effective_disable_thinking
                        and response.status_code == 400
                        and any(
                            tok in response.text.lower()
                            for tok in ("chat_template_kwargs", "enable_thinking", "extra_forbidden")
                        )
                    ):
                        fallback_payload = self._build_payload(
                            prompt=prompt,
                            system_prompt=system_prompt,
                            temperature=temperature,
                            max_tokens=max(max_tokens, self.reasoning_min_tokens),
                            disable_thinking=False,
                        )
                        response = await client.post(url, headers=self._get_headers(), json=fallback_payload)

                if response.status_code in (401, 403):
                    raise ProviderConnectionError(
                        f"NVIDIA API authentication failed (HTTP {response.status_code}): Invalid or unauthorized API key."
                    )

                if response.status_code == 429:
                    retry_after = (getattr(response, "headers", None) or {}).get("Retry-After")
                    last_exc = ProviderRateLimitError("NVIDIA API rate limit exceeded (HTTP 429).")
                    if attempt < self.max_retries:
                        await asyncio.sleep(self._compute_retry_delay(attempt, retry_after))
                        continue
                    raise last_exc

                if response.status_code in (502, 503, 504):
                    retry_after = (getattr(response, "headers", None) or {}).get("Retry-After")
                    last_exc = LLMProviderError(
                        f"NVIDIA API transient error (HTTP {response.status_code}): {scrub_secrets(response.text)}"
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(self._compute_retry_delay(attempt, retry_after))
                        continue
                    raise last_exc

                if response.status_code >= 400:
                    raise LLMProviderError(
                        f"NVIDIA API error (HTTP {response.status_code}): {scrub_secrets(response.text)}"
                    )

                data = response.json()
                content = self._extract_valid_content(data)
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
                details = usage.get("completion_tokens_details") if isinstance(usage.get("completion_tokens_details"), dict) else {}
                self._record_telemetry(
                    latency_ms=elapsed_ms,
                    retries=attempt,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    reasoning_tokens=details.get("reasoning_tokens"),
                )
                logger.debug(f"Nemotron completion returned in {elapsed_ms:.1f}ms (attempts={attempt + 1})")
                return content

            except httpx.TimeoutException as e:
                last_exc = ProviderTimeoutError(
                    f"NVIDIA API request timed out after {self.timeout}s: {scrub_secrets(str(e))}"
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(self._compute_retry_delay(attempt))
                    continue
                raise last_exc
            except httpx.ConnectError as e:
                last_exc = ProviderConnectionError(
                    f"Failed to connect to NVIDIA API at {self.base_url}: {scrub_secrets(str(e))}"
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(self._compute_retry_delay(attempt))
                    continue
                raise last_exc
            except (LLMProviderError, ProviderTimeoutError, ProviderSchemaError):
                raise
            except Exception as e:
                raise LLMProviderError(f"Unexpected NVIDIA API error: {scrub_secrets(str(e))}")

        if last_exc is not None:
            raise last_exc
        raise LLMProviderError("NVIDIA API request failed after bounded retries.")

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        return await self._complete_with_mode(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            disable_thinking=False,
        )

    async def _complete_structured_raw(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> str:
        return await self._complete_with_mode(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=2048,
            disable_thinking=True,
        )

    async def check_health(self) -> ProviderHealthReport:
        if not self.api_key or not str(self.api_key).strip():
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
                model_found = (not models) or (self.model in models) or any(self.model in m for m in models)
                status = ProviderStatus.ONLINE if model_found else ProviderStatus.MODEL_NOT_FOUND
                error_detail = (
                    None
                    if model_found
                    else f"Configured model '{self.model}' was not found in NVIDIA API /models catalog."
                )
                return ProviderHealthReport(
                    provider_name="NVIDIA Nemotron",
                    configured_model=self.model,
                    endpoint=self.base_url,
                    status=status,
                    latency_ms=elapsed_ms,
                    available_models=models[:10],
                    error_detail=error_detail,
                )
            elif resp.status_code in (401, 403):
                return ProviderHealthReport(
                    provider_name="NVIDIA Nemotron",
                    configured_model=self.model,
                    endpoint=self.base_url,
                    status=ProviderStatus.ERROR,
                    error_detail=f"Authentication failed (HTTP {resp.status_code}): Invalid NVIDIA_API_KEY",
                )
            else:
                return ProviderHealthReport(
                    provider_name="NVIDIA Nemotron",
                    configured_model=self.model,
                    endpoint=self.base_url,
                    status=ProviderStatus.ERROR,
                    error_detail=scrub_secrets(f"HTTP {resp.status_code}: {resp.text}"),
                )
        except Exception as e:
            return ProviderHealthReport(
                provider_name="NVIDIA Nemotron",
                configured_model=self.model,
                endpoint=self.base_url,
                status=ProviderStatus.OFFLINE,
                error_detail=scrub_secrets(str(e)),
            )
