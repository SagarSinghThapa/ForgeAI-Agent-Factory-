from enum import Enum
from typing import List, Optional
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
    runs_dir: Optional[Path] = Field(default=None, description="Directory for persistent factory run artifacts")
    drafts_dir: Optional[Path] = Field(default=None, description="Directory for persistent clarification drafts")

    def resolve_runs_dir(self, fallback_root: Optional[Path] = None) -> Path:
        """Resolve durable factory runs directory, supporting persistent volume overrides."""
        base = Path(fallback_root) if fallback_root else Path(self.workspace_root)
        if self.runs_dir is not None:
            p = Path(self.runs_dir)
            return p if p.is_absolute() else (base / p).resolve()
        return (base / "artifacts" / "runs").resolve()

    def resolve_drafts_dir(self, fallback_root: Optional[Path] = None) -> Path:
        """Resolve durable clarification drafts directory, supporting persistent volume overrides."""
        base = Path(fallback_root) if fallback_root else Path(self.workspace_root)
        if self.drafts_dir is not None:
            p = Path(self.drafts_dir)
            return p if p.is_absolute() else (base / p).resolve()
        return (base / "artifacts" / "drafts").resolve()
    
    # Security, Auth & Limits (Phase 12)
    forge_api_token: Optional[str] = Field(default=None, description="Optional bearer token protecting mutations and private runs")
    forge_require_auth: bool = Field(default=False, description="Fail closed when True and FORGE_API_TOKEN is unset")
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001",
        description="Comma-separated allowed CORS origins (never wildcard with credentials)",
    )
    max_concurrent_runs: int = Field(default=2, description="Maximum simultaneous active factory runs")
    rate_limit_requests_per_min: int = Field(default=30, description="Per-IP sliding-window RPM limit for LLM/mutation endpoints")
    max_upload_files: int = Field(default=20, description="Maximum files accepted per upload batch")
    max_batch_upload_mb: int = Field(default=50, description="Maximum aggregate MB per upload batch")
    factory_run_timeout_seconds: float = Field(default=600.0, description="Maximum wall-clock timeout for a factory run")

    # Operational
    environment: str = Field(default="development", description="Environment mode")
    log_level: str = Field(default="INFO", description="Logging verbosity")

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse allowed CORS origins strictly, rejecting wildcard origins."""
        return [
            o.strip().rstrip("/")
            for o in self.cors_origins.split(",")
            if o.strip() and o.strip() != "*"
        ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
