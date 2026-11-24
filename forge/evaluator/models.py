"""Pydantic models for evaluation cases, evidence provenance, datasets, and rejection logs."""

from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EvalCaseCategory(str, Enum):
    """Categories of evaluation cases required by OceanAI assignment and Phase 3 specifications."""

    SINGLE_DOC_FACT = "single_doc_fact"
    MULTI_FACT = "multi_fact"
    CROSS_DOC = "cross_doc"
    AMBIGUOUS = "ambiguous"
    UNSUPPORTED = "unsupported"
    OUT_OF_SCOPE_REFUSAL = "out_of_scope_refusal"
    TOOL_USE = "tool_use"


class ExpectedFact(BaseModel):
    """An individual verifiable fact assertion expected in an answer."""

    statement: str = Field(..., description="Fact statement that must be supported by the response")
    is_negative: bool = Field(default=False, description="True if the fact asserts an exclusion or prohibition")
    critical_keywords: List[str] = Field(
        default_factory=list,
        description="Key terms, quantities, codes, or identifiers that must be present",
    )


class EvidenceProvenance(BaseModel):
    """Precise source locator grounding a test case in ingested document chunks."""

    document_id: str
    filename: str
    page_number: Optional[int] = None
    row_number: Optional[int] = None
    chunk_id: str
    snippet: str


class EvalCase(BaseModel):
    """A single immutable evaluation case."""

    case_id: str = Field(..., description="Stable unique identifier, e.g. eval_001_single_doc")
    category: EvalCaseCategory = Field(..., description="Evaluation case category")
    question: str = Field(..., description="Natural language user question")
    expected_facts: List[ExpectedFact] = Field(
        default_factory=list,
        description="Factual assertions that must be grounded in the answer",
    )
    expected_refusal: bool = Field(
        default=False,
        description="True if the agent MUST refuse to answer this query",
    )
    refusal_rationale: Optional[str] = Field(
        default=None,
        description="Explanation of why refusal is required (mandatory if expected_refusal=True)",
    )
    expected_tool: Optional[str] = Field(
        default=None,
        description="Name of required tool if tool usage is expected (e.g. calculator, csv_lookup)",
    )
    expected_tool_args: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Expected parameters or expression passed to the tool",
    )
    supporting_evidence: List[EvidenceProvenance] = Field(
        default_factory=list,
        description="Exact document chunks backing this question and expected facts",
    )
    acceptance_criteria: str = Field(
        ...,
        description="Clear criteria defining what constitutes a passing answer",
    )
    frozen: bool = Field(
        default=True,
        description="Prevents post-hoc modification after evaluation generation",
    )


class RejectionRecord(BaseModel):
    """Audit log recording a discarded candidate test case and reason for rejection."""

    candidate_question: str
    candidate_category: EvalCaseCategory
    rejection_reason: str
    unverified_evidence: List[str] = Field(default_factory=list)


class EvalDataset(BaseModel):
    """A complete, versioned evaluation suite with active and held-out partitions."""

    dataset_id: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    corpus_hash: str
    generation_prompt_log: Dict[str, Any] = Field(default_factory=dict)
    cases: List[EvalCase] = Field(default_factory=list, description="Active evaluation cases used for optimization")
    held_out_cases: List[EvalCase] = Field(
        default_factory=list,
        description="Isolated held-out evaluation cases kept inaccessible to optimizer loops",
    )
    rejection_log: List[RejectionRecord] = Field(
        default_factory=list,
        description="Audit trail of rejected candidates",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def get_optimization_cases(self) -> List[EvalCase]:
        """Return strictly the active cases, isolating held-out cases from optimization loops."""
        return list(self.cases)

    def get_held_out_cases(self) -> List[EvalCase]:
        """Return held-out cases strictly for final independent validation."""
        return list(self.held_out_cases)

    def save(self, path: Path) -> Path:
        """Persist evaluation dataset to a formatted JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> "EvalDataset":
        """Load and validate an evaluation dataset from JSON."""
        path = Path(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls.model_validate(data)
