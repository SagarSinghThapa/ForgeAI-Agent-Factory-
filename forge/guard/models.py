"""Data models for groundability verification, evidence citations, and assessment reporting."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class GroundabilityStatus(str, Enum):
    """Three-way groundability classification."""

    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"


class RequirementEvidence(BaseModel):
    """Verifiable source evidence citation from an indexed document chunk."""

    doc_id: str = Field(description="Parent document identifier")
    filename: str = Field(description="Original document filename")
    page_number: Optional[int] = Field(
        default=None, description="1-indexed PDF page number if applicable"
    )
    row_number: Optional[int] = Field(
        default=None, description="1-indexed CSV row number if applicable"
    )
    chunk_id: str = Field(description="Deterministic chunk identifier from ingestion index")
    text_snippet: str = Field(description="Verbatim excerpt from chunk corroborating capability")
    bm25_score: float = Field(description="Retrieval relevance score")


class CapabilityAssessment(BaseModel):
    """Evaluation result for an individual capability or requirement topic."""

    capability: str = Field(description="The capability or requirement statement evaluated")
    status: GroundabilityStatus = Field(description="SUPPORTED, PARTIALLY_SUPPORTED, or UNSUPPORTED")
    evidence: List[RequirementEvidence] = Field(
        default_factory=list, description="Corroborating citations from index"
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Verification confidence score")
    reasoning: str = Field(description="Audit explanation of the classification")
    missing_evidence: Optional[str] = Field(
        default=None, description="Explanation of missing information if PARTIALLY_SUPPORTED or UNSUPPORTED"
    )


class GroundabilityReport(BaseModel):
    """Comprehensive groundability audit report for a set of requirements."""

    total_capabilities: int = Field(description="Total capabilities evaluated")
    supported_count: int = Field(default=0, description="Number of fully supported capabilities")
    partially_supported_count: int = Field(
        default=0, description="Number of partially supported capabilities"
    )
    unsupported_count: int = Field(default=0, description="Number of unsupported capabilities")
    all_supported: bool = Field(default=False, description="True only if all capabilities are SUPPORTED")
    assessments: List[CapabilityAssessment] = Field(
        default_factory=list, description="Per-capability assessment results"
    )
    unsupported_capabilities: List[str] = Field(
        default_factory=list, description="List of capability strings that lack document evidence"
    )
    human_approved: bool = Field(
        default=False, description="Whether the checkpoint review was approved"
    )
    review_notes: Optional[str] = Field(default=None, description="Notes from checkpoint review")
