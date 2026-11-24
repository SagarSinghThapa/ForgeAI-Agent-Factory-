"""Centralized provider discovery and initialization for runtime engines."""

import logging
from typing import Optional
import httpx

from forge.core.config import settings
from forge.core.llm.base import BaseLLMClient
from forge.core.llm.nemotron import NVIDIANemotronClient
from forge.core.llm.ollama import OllamaClient

logger = logging.getLogger(__name__)


def get_active_llm_client(preferred_model: Optional[str] = None) -> Optional[BaseLLMClient]:
    """
    Discover and instantiate the best available LLM provider for live agent execution.
    Prioritizes:
    1. Local Ollama if running on 127.0.0.1:11434 with models installed.
    2. Hosted NVIDIA Nemotron if NVIDIA_API_KEY is configured.
    3. None (graceful fallback to deterministic synthesizer).
    """
    # 1. Probe local Ollama first
    try:
        ollama_base = settings.ollama_base_url.rstrip("/")
        root_url = ollama_base[:-3] if ollama_base.endswith("/v1") else ollama_base
        if "localhost" in root_url:
            root_url = root_url.replace("localhost", "127.0.0.1")

        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"{root_url}/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name") for m in data.get("models", []) if m.get("name")]
                if models:
                    # Select target model: preferred_model if installed, else configured, else first available
                    chosen_model = settings.ollama_model
                    if preferred_model and any(preferred_model in m for m in models):
                        chosen_model = preferred_model
                    elif not any(chosen_model in m for m in models):
                        # Configured model not present; pick first available installed model
                        chosen_model = models[0]

                    logger.info(f"Initialized active local Ollama client with model: {chosen_model}")
                    return OllamaClient(
                        base_url=f"{root_url}/v1",
                        model=chosen_model,
                        timeout=settings.ollama_timeout_seconds,
                    )
    except Exception as e:
        logger.debug(f"Local Ollama not available for interactive chat: {e}")

    # 2. Check NVIDIA Nemotron
    if settings.nvidia_api_key:
        logger.info("Initialized active NVIDIA Nemotron client for chat.")
        return NVIDIANemotronClient()

    # 3. No live LLM available
    return None
