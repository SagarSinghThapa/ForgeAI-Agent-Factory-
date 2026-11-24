"""Data models for intake interview questions, answers, and structured requirements contracts."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ClarificationQuestion(BaseModel):
    """A targeted question generated to resolve ambiguity in requirements."""

    question_id: str = Field(description="Unique identifier e.g. q1, q2")
    question: str = Field(description="The clarifying question text")
    rationale: str = Field(description="Why this question is necessary")
    default_answer: str = Field(description="Safe, conservative default answer for unattended execution")
    category: Literal["scope", "audience", "tone", "refusals", "operational"] = Field(
        default="scope", description="Requirement category addressed"
    )


class ClarificationAnswer(BaseModel):
    """An answered clarification question with source metadata."""

    question_id: str = Field(description="Referenced question ID")
    question: str = Field(description="Question text")
    answer: str = Field(description="Provided answer text")
    is_default: bool = Field(default=False, description="True if default answer was used in unattended mode")
    category: Optional[str] = Field(default=None, description="Category of the question")


class StructuredRequirements(BaseModel):
    """Formal requirements specification synthesized from brief, documents, and interview."""

    project_name: str = Field(description="Descriptive name of the agent to generate")
    brief: str = Field(description="Original business brief text")
    scope: str = Field(description="Explicit operational boundaries and purpose")
    target_audience: str = Field(description="Intended users of the agent")
    tone: str = Field(description="Communication tone and persona")
    must_answer_topics: List[str] = Field(
        default_factory=list, description="Core topics and capabilities the agent must support"
    )
    must_refuse_topics: List[str] = Field(
        default_factory=list, description="Explicit boundaries and topics the agent must refuse"
    )
    assumptions: List[str] = Field(
        default_factory=list, description="Assumptions adopted during intake or unattended mode"
    )
    clarifications_log: List[ClarificationAnswer] = Field(
        default_factory=list, description="Full log of questions and answers"
    )
    unsupported_requirements: List[str] = Field(
        default_factory=list, description="Documented unsupported or out-of-scope requests"
    )
    version: str = Field(default="1.0.0", description="Requirements contract version")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional context metadata")
