"""Data models for failure taxonomy, diagnostic classification, and mutation records."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class FailureCategory(str, Enum):
    """The four primary mandatory OceanAI failure categories plus unverified state."""

    RETRIEVAL_MISS = "retrieval_miss"
    PROMPT_DEFECT = "prompt_defect"
    HALLUCINATION = "hallucination"
    WRONG_REFUSAL = "wrong_refusal"
    UNVERIFIED = "unverified"


class FailureSubcategory(str, Enum):
    """Fine-grained diagnostic subcategories for targeted remediation."""

    NONE = "none"
    TOOL_DEFECT = "tool_defect"
    CITATION_ERROR = "citation_error"
    CONTRACT_VIOLATION = "contract_violation"
    FALSE_REFUSAL = "false_refusal"
    FALSE_ACCEPTANCE = "false_acceptance"
    MISSING_FACTS = "missing_facts"
    CONTRADICTION = "contradiction"
    JUDGE_UNAVAILABLE = "judge_unavailable"


class DiagnosticRecord(BaseModel):
    """Diagnostic autopsy record for a single non-passing evaluation case."""

    case_id: str
    question: str
    primary_category: FailureCategory
    subcategory: FailureSubcategory = FailureSubcategory.NONE
    confidence: float = Field(..., ge=0.0, le=1.0, description="Diagnostic confidence score")
    uncertainty_flag: bool = Field(
        default=False, description="True if classification has high ambiguity or judge is unverified"
    )
    diagnostic_reasoning: str = Field(..., description="Explanation of why this failure category was diagnosed")
    expected_facts_summary: List[str] = Field(default_factory=list)
    retrieved_evidence_summary: List[str] = Field(default_factory=list)
    agent_response_summary: str = Field(default="")
    recommended_action: str = Field(default="", description="Proposed remediation path for patcher")


class DiagnosisSummary(BaseModel):
    """Summary of all failure diagnoses across an evaluation run."""

    total_evaluated: int
    total_passed: int
    total_failures: int
    category_counts: Dict[str, int] = Field(default_factory=dict)
    subcategory_counts: Dict[str, int] = Field(default_factory=dict)
    diagnostics: List[DiagnosticRecord] = Field(default_factory=list)
    primary_bottleneck: Optional[FailureCategory] = Field(
        default=None, description="Most frequent failure category requiring highest-priority patch"
    )
