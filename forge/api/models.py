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
    execution_mode: Optional[str] = None
    provider: Optional[str] = None
    model_name: Optional[str] = None
    llm_calls_count: Optional[int] = None
    retry_count: Optional[int] = None
    llm_latency_ms: Optional[float] = None
    token_usage: Optional[Dict[str, Optional[int]]] = None
    fallback_used: Optional[bool] = None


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
    can_resume: bool = False
    dev_pass_rate: Optional[float] = None
    held_out_pass_rate: Optional[float] = None
    readiness_verdict: Optional[str] = None
    execution_mode: Optional[str] = None
    provider: Optional[str] = None
    model_name: Optional[str] = None
    llm_calls_count: Optional[int] = None
    retry_count: Optional[int] = None
    llm_latency_ms: Optional[float] = None
    token_usage: Optional[Dict[str, Optional[int]]] = None
    fallback_used: Optional[bool] = None


class ClarificationQuestionItem(BaseModel):
    """Targeted clarification question produced by IntakeInterviewer before build."""
    question_id: str
    question: str
    rationale: str
    default_answer: str
    category: str = "scope"


class ClarifyDraftFileItem(BaseModel):
    """Staged uploaded file metadata inside a clarification draft."""
    filename: str
    size_bytes: int
    sha256_hash: str


class ClarifyDraftResponse(BaseModel):
    """Response returned by POST /api/runs/clarify with staged files and <= 5 questions."""
    draft_id: str
    created_at: str
    expires_at: str
    brief: str
    model_provider: str
    model_name: str
    files: List[ClarifyDraftFileItem] = Field(default_factory=list)
    total_chunks: int = 0
    questions: List[ClarificationQuestionItem] = Field(default_factory=list)
    provider_status: str = "online"


class KnowledgeChunkItem(BaseModel):
    """Indexed document chunk metadata and preview text for Knowledge Base inspector."""
    chunk_id: str
    doc_id: str
    filename: str
    doc_type: str
    chunk_index: int = 0
    total_chunks: int = 1
    page_number: Optional[int] = None
    row_number: Optional[int] = None
    char_count: int = 0
    content: str = ""


class KnowledgeDocumentItem(BaseModel):
    """Indexed corpus document metadata for Knowledge Base cards."""
    doc_id: str
    filename: str
    doc_type: str
    char_count: int = 0
    page_count: Optional[int] = None
    row_count: Optional[int] = None
    chunks_count: int = 0
    excerpt: str = ""


class KnowledgeBaseResponse(BaseModel):
    """Knowledge Base inventory and indexed chunks for a specific run."""
    run_id: str
    total_docs: int = 0
    total_chunks: int = 0
    documents: List[KnowledgeDocumentItem] = Field(default_factory=list)
    chunks: List[KnowledgeChunkItem] = Field(default_factory=list)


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


class ChatMessageRecord(BaseModel):
    """Persisted single chat turn message restored from SQLite."""
    id: Optional[int] = None
    run_id: str
    conversation_id: str = "default"
    sender: str
    text: str
    citations: List[CitationModel] = Field(default_factory=list)
    refusal: bool = False
    refusal_reason: Optional[str] = None
    latency_ms: float = 0.0
    tools_called: List[Dict[str, Any]] = Field(default_factory=list)
    grounded: bool = True
    created_at: str = ""


class ChatHistoryResponse(BaseModel):
    """Persisted multi-turn chat transcript for a run."""
    run_id: str
    conversation_id: Optional[str] = None
    messages: List[ChatMessageRecord] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """API health status."""
    status: str = "online"
    service: str = "ForgeAI REST API"
    version: str = "1.0.0"
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
