import os
import pytest
from forge.core.config import Settings, ProviderType
from forge.core.errors import ErrorTaxonomy, ValidationError, SecurityViolationError
from forge.core.logging import scrub_secrets, StructuredLogger


def test_settings_default():
    settings = Settings(_env_file=None)
    assert settings.llm_provider in [ProviderType.NEMOTRON, ProviderType.OLLAMA]
    assert settings.nvidia_model == "nvidia/nemotron-3.5-lightning-30b-a3b"
    assert settings.nvidia_reasoning_min_tokens == 2048
    assert "integrate.api.nvidia.com" in settings.nvidia_base_url
    assert "localhost:11434" in settings.ollama_base_url
    assert settings.environment == "development"


def test_settings_override(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "custom-model:v1")
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-testkey123456789012")

    custom_settings = Settings()
    assert custom_settings.llm_provider == ProviderType.OLLAMA
    assert custom_settings.ollama_model == "custom-model:v1"
    assert custom_settings.nvidia_api_key == "nvapi-testkey123456789012"


def test_secret_scrubbing():
    raw_text = "Call failed with Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secret and key nvapi-12345678901234567890"
    scrubbed = scrub_secrets(raw_text)
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in scrubbed
    assert "nvapi-12345678901234567890" not in scrubbed
    assert "***REDACTED***" in scrubbed


def test_error_taxonomy_and_exceptions():
    err = ValidationError("Bad input parameter", details={"field": "brief"})
    assert err.code == ErrorTaxonomy.VALIDATION_INPUT
    assert err.message == "Bad input parameter"
    assert err.to_dict()["error_code"] == "VALIDATION_INPUT"
    assert err.to_dict()["details"] == {"field": "brief"}

    sec_err = SecurityViolationError("Path traversal blocked")
    assert sec_err.code == ErrorTaxonomy.SECURITY_VIOLATION
