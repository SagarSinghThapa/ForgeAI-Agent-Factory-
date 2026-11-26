"""Data models and schemas for factory configuration, lifecycle stages, telemetry, and artifact manifests."""

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class FactoryStage(str, Enum):
    """Lifecycle stages of the end-to-end agent factory."""

    INITIALIZATION = "initialization"
    INGESTION = "ingestion"
    INTAKE = "intake"
    GROUNDABILITY = "groundability"
    AGENT_SYNTHESIS = "agent_synthesis"
    EVAL_GENERATION = "eval_generation"
    BASELINE_EVAL = "baseline_eval"
    CRITIC_OPTIMIZATION = "critic_optimization"
    HELD_OUT_VALIDATION = "held_out_validation"
    REPORTING = "reporting"
    PACKAGING = "packaging"
    COMPLETED = "completed"
    FAILED = "failed"


class StageTelemetry(BaseModel):
    """Telemetry metrics recorded for a single lifecycle stage."""

    stage: FactoryStage
    stage_index: int
    start_time: str
    end_time: str
    duration_ms: float
    status: str = "success"
    metrics: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


class FactoryConfig(BaseModel):
    """Configuration parameters guiding a factory generation run."""

    brief: str = Field(..., description="1-paragraph business brief or requirements statement")
    documents_dir: Path = Field(..., description="Directory containing input documents")
    output_dir: Path = Field(..., description="Destination directory for all generated artifacts")
    model_provider: str = Field(default="ollama", description="LLM provider: ollama or nemotron")
    model_name: str = Field(default="llama3.2:3b", description="Model identifier")
    max_iterations: int = Field(default=3, description="Maximum critic-optimizer iterations (capped at 3)")
    unattended: bool = Field(default=True, description="True for headless execution with conservative defaults")
    min_eval_cases: int = Field(default=20, description="Minimum evidence-backed evaluation cases to generate")
    timeout_seconds: float = Field(default=120.0, description="Inference timeout in seconds")
    clarification_answers: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Optional pre-collected clarification answers from interactive UI dialogue",
    )


class ArtifactManifestItem(BaseModel):
    """Audit metadata for an exported artifact file."""

    relative_path: str
    absolute_path: str
    size_bytes: int
    sha256_hash: str
    description: str


class FactoryRunManifest(BaseModel):
    """Comprehensive, reproducible execution manifest of an entire factory run."""

    run_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    config: FactoryConfig
    stages: List[StageTelemetry] = Field(default_factory=list)
    total_duration_ms: float = 0.0
    initial_version: str = ""
    final_version: str = ""
    baseline_pass_rate: float = 0.0
    final_dev_pass_rate: float = 0.0
    held_out_pass_rate: Optional[float] = None
    readiness_verdict: str = ""
    execution_mode: str = "deterministic_only"
    provider: Optional[str] = None
    model_name: Optional[str] = None
    llm_calls_count: int = 0
    retry_count: int = 0
    llm_latency_ms: float = 0.0
    token_usage: Dict[str, Optional[int]] = Field(default_factory=dict)
    fallback_used: bool = False
    artifacts: List[ArtifactManifestItem] = Field(default_factory=list)
    status: str = "success"
    error: Optional[str] = None
