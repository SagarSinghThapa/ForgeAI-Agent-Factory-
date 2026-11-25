import json
import re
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
