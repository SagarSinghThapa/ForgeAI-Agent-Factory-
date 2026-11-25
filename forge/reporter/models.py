"""Data models and schemas for honest quality reports, scorecards, and failure post-mortems."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ReadinessVerdict(str, Enum):
    """Production readiness determination based on evidence."""

    READY_FOR_DEPLOYMENT = "ready_for_deployment"
    CONDITIONAL_APPROVAL = "conditional_approval"
    NEEDS_HUMAN_REVIEW = "needs_human_review"


class FailurePostMortem(BaseModel):
    """Detailed forensic analysis of an unresolved failed evaluation case."""

    case_id: str
    category: str
    subcategory: str = "none"
    question: str
    expected_facts: List[str] = Field(default_factory=list)
    actual_response: str = ""
    retrieved_evidence_snippets: List[str] = Field(default_factory=list)
    diagnosis: str
    root_cause_explanation: str = Field(
        ..., description="Honest, candid technical explanation of why this case failed or resisted optimization"
    )


class IterationScorecard(BaseModel):
    """Audit scorecard for a single evaluation iteration."""

    iteration_index: int
    agent_version: str
    status: str
    pass_rate: float
    total_cases: int
    passed_cases: int
    failed_cases: int
    error_cases: int
    unverified_cases: int
    patch_summary: Optional[str] = None
    category_scores: Dict[str, float] = Field(default_factory=dict)


class QualityReport(BaseModel):
    """Comprehensive, unvarnished quality and verification report."""

    report_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    agent_id: str
    agent_name: str
    initial_version: str
    final_version: str
    readiness_verdict: ReadinessVerdict
    execution_mode: str = "deterministic_only"
    provider: Optional[str] = None
    model_name: Optional[str] = None
    llm_calls_count: int = 0
    retry_count: int = 0
    llm_latency_ms: float = 0.0
    token_usage: Dict[str, Optional[int]] = Field(default_factory=dict)
    fallback_used: bool = False
    executive_summary: str
    baseline_pass_rate: float
    final_dev_pass_rate: float
    held_out_pass_rate: Optional[float] = None
    total_eval_cases: int
    dev_cases_count: int
    held_out_cases_count: int
    iterations_completed: int
    scorecards: List[IterationScorecard] = Field(default_factory=list)
    applied_patches: List[Dict[str, Any]] = Field(default_factory=list)
    unresolved_failures: List[FailurePostMortem] = Field(default_factory=list)
    disclosures_and_limitations: List[str] = Field(default_factory=list)
