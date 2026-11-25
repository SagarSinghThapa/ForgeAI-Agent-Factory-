import json
import re
import threading
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, Optional, Type, TypeVar
from pydantic import BaseModel, Field

from forge.core.errors import ForgeBaseException, ErrorTaxonomy

T = TypeVar("T", bound=BaseModel)


class ProviderStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    ERROR = "ERROR"


class ProviderHealthReport(BaseModel):
    provider_name: str
    configured_model: str
    endpoint: str
    status: ProviderStatus
    latency_ms: Optional[float] = None
    available_models: list[str] = Field(default_factory=list)
    error_detail: Optional[str] = None


class ClientTelemetrySnapshot(BaseModel):
    """Cumulative inference telemetry recorded from genuine provider responses."""

    provider: str = "unknown"
    model: str = "unknown"
    call_count: int = 0
    retry_count: int = 0
    last_latency_ms: Optional[float] = None
    total_latency_ms: float = 0.0
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    reasoning_tokens: Optional[int] = None
    usage_reported_calls: int = 0


class LLMProviderError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.PROVIDER_UNAVAILABLE, details=details)


class ProviderConnectionError(LLMProviderError):
    pass


class ProviderTimeoutError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.TIMEOUT, details=details)


class ProviderRateLimitError(LLMProviderError):
    pass


class ProviderSchemaError(ForgeBaseException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code=ErrorTaxonomy.VALIDATION_INPUT, details=details)


def extract_json_payload(raw_text: str) -> Dict[str, Any]:
    """
    Extracts and parses a JSON object from LLM response text,
    robustly handling markdown code fences, preambles, and conversational artifacts.
    """
    if not raw_text or not raw_text.strip():
        raise ProviderSchemaError("LLM returned empty or whitespace-only response")

    text = raw_text.strip()

    # Case 1: Markdown code block ```json ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if match:
        candidate = match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Case 2: Direct JSON parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Case 3: Outermost JSON object extraction { ... }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        snippet = text[first_brace : last_brace + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError as err:
            raise ProviderSchemaError(f"Malformed JSON object in LLM response: {err}")

    # Case 4: Outermost JSON array extraction [ ... ]
    first_bracket = text.find("[")
    last_bracket = text.rfind("]")
    if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
        snippet = text[first_bracket : last_bracket + 1]
        try:
            return json.loads(snippet)
        except json.JSONDecodeError as err:
            raise ProviderSchemaError(f"Malformed JSON array in LLM response: {err}")

    raise ProviderSchemaError("No valid JSON structure found in LLM response")


class BaseLLMClient(ABC):
    """Abstract base class for all LLM providers in ForgeAI."""

    def _ensure_telemetry(self) -> None:
        if not hasattr(self, "_telemetry_lock"):
            self._telemetry_lock = threading.Lock()
        if not hasattr(self, "_telemetry"):
            self._telemetry = ClientTelemetrySnapshot(
                provider=type(self).__name__,
                model=getattr(self, "model", "unknown"),
            )

    def _init_telemetry(self, provider: str, model: str) -> None:
        self._ensure_telemetry()
        with self._telemetry_lock:
            self._telemetry = ClientTelemetrySnapshot(provider=provider, model=model)

    def _record_telemetry(
        self,
        latency_ms: float,
        retries: int = 0,
        prompt_tokens: Optional[int] = None,
        completion_tokens: Optional[int] = None,
        reasoning_tokens: Optional[int] = None,
    ) -> None:
        self._ensure_telemetry()
        with self._telemetry_lock:
            snap = self._telemetry
            snap.call_count += 1
            snap.retry_count += max(0, retries)
            snap.last_latency_ms = round(latency_ms, 2)
            snap.total_latency_ms = round(snap.total_latency_ms + latency_ms, 2)
            if any(v is not None for v in (prompt_tokens, completion_tokens, reasoning_tokens)):
                snap.usage_reported_calls += 1
                if prompt_tokens is not None:
                    snap.prompt_tokens = (snap.prompt_tokens or 0) + int(prompt_tokens)
                if completion_tokens is not None:
                    snap.completion_tokens = (snap.completion_tokens or 0) + int(completion_tokens)
                if reasoning_tokens is not None:
                    snap.reasoning_tokens = (snap.reasoning_tokens or 0) + int(reasoning_tokens)

    def get_telemetry(self) -> ClientTelemetrySnapshot:
        """Return a thread-safe snapshot of recorded provider inference telemetry."""
        self._ensure_telemetry()
        with self._telemetry_lock:
            return self._telemetry.model_copy()

    def reset_telemetry(self) -> None:
        """Reset recorded telemetry counters while preserving provider and model identity."""
        self._ensure_telemetry()
        with self._telemetry_lock:
            self._telemetry = ClientTelemetrySnapshot(
                provider=self._telemetry.provider,
                model=self._telemetry.model,
            )

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        """Asynchronously generate a text completion."""
        pass

    @abstractmethod
    async def check_health(self) -> ProviderHealthReport:
        """Probe the provider and return honest health and latency diagnostics."""
        pass

    async def _complete_structured_raw(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> str:
        """Internal hook allowing providers to disable reasoning tokens for strict JSON calls."""
        return await self.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
        )

    async def complete_structured(
        self,
        prompt: str,
        schema: Type[T],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_retries: int = 2,
    ) -> T:
        """
        Generate completion and strictly validate against a Pydantic schema with bounded retries.
        Does NOT alter factual content silently.
        """
        json_instruction = (
            f"\n\nYou MUST respond ONLY with a valid JSON object matching this schema:\n"
            f"{json.dumps(schema.model_json_schema(), indent=2)}\n"
            f"Do not include commentary or markdown wrappers outside the JSON."
        )
        augmented_prompt = prompt + json_instruction

        last_error = None
        for attempt in range(max_retries + 1):
            retry_prompt = augmented_prompt
            if attempt > 0 and last_error:
                retry_prompt += f"\n\nPrevious attempt failed schema validation: {last_error}. Please correct the JSON syntax."

            raw_response = await self._complete_structured_raw(
                prompt=retry_prompt,
                system_prompt=system_prompt,
                temperature=temperature,
            )

            try:
                parsed_dict = extract_json_payload(raw_response)
                return schema.model_validate(parsed_dict)
            except Exception as e:
                last_error = str(e)

        raise ProviderSchemaError(
            f"Failed to generate structured output matching {schema.__name__} after {max_retries + 1} attempts. Last error: {last_error}"
        )

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        """Synchronous completion helper."""
        import asyncio
        import concurrent.futures
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    return pool.submit(
                        asyncio.run,
                        self.complete(prompt, system_prompt, temperature, max_tokens)
                    ).result()
            return loop.run_until_complete(
                self.complete(prompt, system_prompt, temperature, max_tokens)
            )
        except RuntimeError:
            return asyncio.run(
                self.complete(prompt, system_prompt, temperature, max_tokens)
            )
