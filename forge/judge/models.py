"""Pydantic models for evaluation verdicts, deterministic checks, and semantic checks."""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class VerdictStatus(str, Enum):
    """Evaluation status returned by the judge."""

    PASS = "pass"
    FAIL = "fail"
    INCONCLUSIVE = "inconclusive"
    UNVERIFIED = "unverified"  # Used when judge model times out or is offline (Requirement 11)


class DeterministicChecks(BaseModel):
    """Fast, zero-cost deterministic validation rules."""

    contract_compliance: bool = Field(..., description="Response format and fields adhere to output contract")
    citation_validity: bool = Field(..., description="Every cited chunk ID exists in retrieved context")
    citation_provenance: bool = Field(..., description="Cited chunks substantiate asserted facts")
    refusal_correctness: bool = Field(..., description="Response refusal matches test case expectation")
    tool_selection_validity: bool = Field(..., description="Required tool called, zero unauthorized tools called")
    fact_containment_score: float = Field(..., description="Ratio of expected critical keywords contained in answer")
    passed: bool = Field(..., description="True if all critical deterministic checks pass")
    failures: List[str] = Field(default_factory=list, description="List of deterministic rule violations")


class SemanticChecks(BaseModel):
    """Model-assisted semantic evaluation across factual and reasoning dimensions."""

    factual_consistency_score: float = Field(..., description="Consistency with retrieved evidence (0.0 to 1.0)")
    claim_support_score: float = Field(..., description="Degree to which claims are grounded in evidence (0.0 to 1.0)")
    contradiction_detected: bool = Field(default=False, description="True if answer contradicts evidence")
    missing_critical_facts: List[str] = Field(default_factory=list, description="Expected facts absent from answer")
    refusal_reasoning_quality: float = Field(default=1.0, description="Quality of refusal rationale if applicable")
    verbosity_penalty: float = Field(default=0.0, description="Penalty deducted for extraneous ungrounded verbosity")
    passed: bool = Field(..., description="True if semantic scores exceed passing threshold without contradictions")
    explanation: str = Field(..., description="Semantic evaluation rationale")
    quoted_evidence: List[str] = Field(default_factory=list, description="Exact quotes extracted before grading")


class JudgeVerdict(BaseModel):
    """Complete evaluation verdict combining deterministic and semantic assessments."""

    case_id: str
    status: VerdictStatus
    confidence: float = Field(..., description="Confidence score from 0.0 to 1.0")
    overall_score: float = Field(..., description="Normalized overall score from 0.0 to 1.0")
    deterministic_checks: DeterministicChecks
    semantic_checks: Optional[SemanticChecks] = None
    explanation: str
    failure_reasons: List[str] = Field(default_factory=list)
    uncertainty_flag: bool = Field(default=False, description="True if scores are in inconclusive borderline range")
