"""Pydantic data models and schemas for ForgeAI REST API."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RunSummaryResponse(BaseModel):
    """Summary of a factory run for dashboard list views."""
    run_id: str
    title: str = ""
    brief_excerpt: str = ""
    created_at: str = ""
    status: str = "completed"
    dev_pass_rate: Optional[float] = None
    held_out_pass_rate: Optional[float] = None
    readiness_verdict: Optional[str] = None
    artifacts_count: int = 0
    is_demo: bool = False


class StageTelemetryItem(BaseModel):
    """Telemetry item for an individual factory stage."""
    stage: str
    stage_index: int
    status: str = "completed"
    duration_ms: float = 0.0
    error: Optional[str] = None


class RunStatusResponse(BaseModel):
    """Live status and stage telemetry of an active or past run."""
    run_id: str
    status: str = "completed"  # pending, running, completed, failed
    current_stage: str = "COMPLETE"
    stage_index: int = 9
    total_stages: int = 9
    stages: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None
    artifacts_count: int = 0
    dev_pass_rate: Optional[float] = None
    held_out_pass_rate: Optional[float] = None
    readiness_verdict: Optional[str] = None


class CitationModel(BaseModel):
    """Verified citation item from agent retrieval grounding."""
    doc_id: str
    filename: Optional[str] = None
    chunk_id: Optional[str] = None
    page_number: Optional[int] = None
    row_number: Optional[int] = None
    excerpt: str = ""
    verified: bool = True


class ChatTurnRequest(BaseModel):
    """User query sent to a generated agent."""
    query: str
    conversation_id: Optional[str] = None


class ChatTurnResponse(BaseModel):
    """Generated agent response with verified citations and refusal protocol flags."""
    response: str
    citations: List[CitationModel] = Field(default_factory=list)
    refusal: bool = False
    refusal_reason: Optional[str] = None
    latency_ms: float = 0.0
    tools_called: List[Dict[str, Any]] = Field(default_factory=list)
    grounded: bool = True


class HealthResponse(BaseModel):
    """API health status."""
    status: str = "online"
    service: str = "ForgeAI REST API"
    version: str = "1.0.0"
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
