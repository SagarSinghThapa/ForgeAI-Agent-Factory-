"""Centralized provider discovery and initialization for runtime engines."""

import logging
from typing import Optional
import httpx

from forge.core.config import ProviderType, settings
from forge.core.llm.base import BaseLLMClient, ProviderConnectionError
from forge.core.llm.nemotron import NVIDIANemotronClient
from forge.core.llm.ollama import OllamaClient

logger = logging.getLogger(__name__)


def _resolve_ollama_client(model_name: Optional[str] = None, strict: bool = True) -> Optional[OllamaClient]:
    """Probe local Ollama and instantiate OllamaClient if reachable and model is valid."""
    ollama_base = settings.ollama_base_url.rstrip("/")
    root_url = ollama_base[:-3] if ollama_base.endswith("/v1") else ollama_base
    if "localhost" in root_url:
        root_url = root_url.replace("localhost", "127.0.0.1")

    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"{root_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        if strict:
            raise ProviderConnectionError(
                f"Local Ollama daemon is unreachable at {root_url}: {exc}"
            ) from exc
        logger.debug(f"Local Ollama not available: {exc}")
        return None

    models = [m.get("name") for m in data.get("models", []) if m.get("name")]
    if not models:
        if strict:
            raise ProviderConnectionError(
                f"Local Ollama at {root_url} has no installed models."
            )
        return None

    if model_name:
        matched = next((m for m in models if m == model_name or model_name in m), None)
        if not matched:
            if strict:
                raise ProviderConnectionError(
                    f"Requested Ollama model '{model_name}' is not installed. Available: {', '.join(models[:10])}"
                )
            return None
        chosen_model = matched
    else:
        default_model = settings.ollama_model
        matched = next((m for m in models if m == default_model or default_model in m), None)
        chosen_model = matched or models[0]

    logger.info(f"Initialized local Ollama client with model: {chosen_model}")
    return OllamaClient(
        base_url=f"{root_url}/v1",
        model=chosen_model,
        timeout=settings.ollama_timeout_seconds,
    )


def resolve_llm_client(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    strict: bool = True,
) -> Optional[BaseLLMClient]:
    """
    Resolve an explicit or configured LLM provider without silent cross-provider substitution.

    Args:
        provider: Explicit provider name ('nemotron' or 'ollama'). Defaults to settings.llm_provider.
        model_name: Optional model identifier override.
        strict: If True, raise ProviderConnectionError when credentials/daemon/model are unavailable.
    """
    target = (provider or settings.llm_provider.value).strip().lower()

    if target == ProviderType.NEMOTRON.value:
        if not settings.nvidia_api_key or not str(settings.nvidia_api_key).strip():
            if strict:
                raise ProviderConnectionError(
                    "NVIDIA_API_KEY is not configured; cannot initialize NVIDIA Nemotron provider."
                )
            return None
        chosen_model = model_name or settings.nvidia_model
        logger.info(f"Initialized NVIDIA Nemotron client with model: {chosen_model}")
        return NVIDIANemotronClient(model=chosen_model)

    if target == ProviderType.OLLAMA.value:
        return _resolve_ollama_client(model_name=model_name, strict=strict)

    raise ValueError(f"Unsupported LLM provider '{provider}'. Supported providers: nemotron, ollama.")


def get_active_llm_client(preferred_model: Optional[str] = None) -> Optional[BaseLLMClient]:
    """
    Discover the active LLM provider honoring settings.llm_provider first.
    Falls back to secondary provider or None only when the primary is unconfigured in non-strict mode.
    """
    primary = settings.llm_provider.value
    secondary = (
        ProviderType.OLLAMA.value
        if primary == ProviderType.NEMOTRON.value
        else ProviderType.NEMOTRON.value
    )

    client = resolve_llm_client(provider=primary, model_name=preferred_model, strict=False)
    if client is not None:
        return client

    # If preferred_model was specific to primary (e.g., an nvidia/* ID), do not reject secondary on model mismatch
    return resolve_llm_client(provider=secondary, model_name=None, strict=False)
