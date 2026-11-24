"""Data models and Pydantic schemas for declarative agent definitions."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RetrievalConfig(BaseModel):
    """Retrieval parameters and citation constraints."""

    index_path: Optional[str] = Field(default=None, description="Path to persisted BM25 index")
    chunk_size: int = Field(default=500, description="Chunk size in characters")
    chunk_overlap: int = Field(default=100, description="Chunk overlap in characters")
    top_k: int = Field(default=5, description="Number of chunks to retrieve per turn")
    require_citations: bool = Field(default=True, description="Enforce verifiable citation citations")
    query_expansion_enabled: bool = Field(default=True, description="Enable vocabulary expansion")


class ToolBinding(BaseModel):
    """Binding specification for an attached tool."""

    tool_name: str = Field(..., description="Unique tool identifier in registry")
    description: str = Field(..., description="Description of the tool purpose")
    permissions: Dict[str, Any] = Field(default_factory=dict, description="Execution permissions")


class OutputContract(BaseModel):
    """Contract defining agent response structure and citation requirements."""

    format: str = Field(default="json", description="Output serialization format")
    schema_definition: Dict[str, Any] = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "response": {"type": "string"},
                "citations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "filename": {"type": "string"},
                            "page_number": {"type": ["integer", "null"]},
                            "row_number": {"type": ["integer", "null"]},
                            "chunk_id": {"type": "string"},
                            "excerpt": {"type": "string"},
                        },
                        "required": ["filename", "chunk_id"],
                    },
                },
                "refusal": {"type": "boolean"},
                "tools_called": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["response", "citations", "refusal"],
        },
        description="JSON Schema defining valid response payload",
    )
    citation_format: str = Field(
        default="[Source: {filename} Page/Row {location}]",
        description="Text representation of citation badge",
    )


class ModelConfig(BaseModel):
    """LLM provider and inference hyperparameter configuration."""

    provider: str = Field(default="ollama", description="Provider identifier (ollama, nemotron)")
    model: str = Field(default="llama3.2:3b", description="Model name or checkpoint")
    temperature: float = Field(default=0.0, description="Sampling temperature")
    max_tokens: int = Field(default=2048, description="Maximum tokens to generate")


class AgentDefinition(BaseModel):
    """Complete, portable declarative agent blueprint."""

    agent_id: str = Field(..., description="Unique agent identifier")
    name: str = Field(..., description="Human-readable agent title")
    version: str = Field(default="1.0.0", description="Semantic version of the definition")
    identity: str = Field(..., description="Persona and role definition")
    purpose: str = Field(..., description="Core operational mission")
    system_prompt: str = Field(..., description="Fully synthesized system instructions")
    approved_scope: List[str] = Field(
        default_factory=list, description="Strictly verified, grounded capabilities"
    )
    refusal_boundaries: List[str] = Field(
        default_factory=list, description="Explicit boundaries and unsupported capabilities to refuse"
    )
    audience: str = Field(..., description="Intended target user demographic")
    tone: str = Field(..., description="Communication tone guidelines")
    retrieval_config: RetrievalConfig = Field(default_factory=RetrievalConfig)
    tools: List[ToolBinding] = Field(default_factory=list, description="Attached and permitted tools")
    output_contract: OutputContract = Field(default_factory=OutputContract)
    llm_config: ModelConfig = Field(default_factory=ModelConfig)
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Audit and lineage metadata")

    def save(self, file_path: Path) -> None:
        """Persist definition to a versioned JSON file."""
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(self.model_dump_json(indent=2))

    @classmethod
    def load(cls, file_path: Path) -> "AgentDefinition":
        """Load and validate an agent definition from JSON."""
        file_path = Path(file_path)
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.model_validate(data)
