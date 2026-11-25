from enum import Enum
from typing import Optional
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ProviderType(str, Enum):
    NEMOTRON = "nemotron"
    OLLAMA = "ollama"


class Settings(BaseSettings):
    # LLM Settings
    llm_provider: ProviderType = Field(default=ProviderType.NEMOTRON, description="Active LLM provider")
    
    # NVIDIA Nemotron
    nvidia_api_key: Optional[str] = Field(default=None, description="NVIDIA API Key for hosted inference")
    nvidia_base_url: str = Field(default="https://integrate.api.nvidia.com/v1", description="NVIDIA API base URL")
    nvidia_model: str = Field(
        default="nvidia/nemotron-3.5-lightning-30b-a3b",
        description="Default Nemotron model identifier",
    )
    nvidia_reasoning_min_tokens: int = Field(
        default=2048,
        description="Minimum max_tokens floor when reasoning/thinking mode is active",
    )
    nvidia_timeout_seconds: float = Field(default=60.0, description="NVIDIA API call timeout in seconds")
    
    # Local Ollama
    ollama_base_url: str = Field(default="http://localhost:11434/v1", description="Ollama API base URL")
    ollama_model: str = Field(default="llama3.1:latest", description="Local Ollama model identifier")
    ollama_timeout_seconds: float = Field(default=120.0, description="Ollama local call timeout in seconds")
    
    # Persistence
    database_url: str = Field(default="sqlite:///./forge.db", description="SQLite database connection URL")
    workspace_root: Path = Field(default=Path("./").resolve(), description="Root path for file operations")
    
    # Operational
    environment: str = Field(default="development", description="Environment mode")
    log_level: str = Field(default="INFO", description="Logging verbosity")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
