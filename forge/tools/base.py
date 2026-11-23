from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class ToolResponseStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"


class ToolRegistration(BaseModel):
    name: str = Field(..., description="Unique tool name")
    description: str = Field(..., description="Clear explanation of the tool functionality")
    input_schema: Dict[str, Any] = Field(..., description="JSONSchema defining allowed arguments")


class ToolRequest(BaseModel):
    tool_name: str = Field(..., description="Name of the requested tool")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Execution arguments")
    request_id: str = Field(..., description="Tracing identifier")


class ToolResponse(BaseModel):
    status: ToolResponseStatus = Field(..., description="Execution status")
    result: Any = Field(default=None, description="Output result payload")
    error_code: Optional[str] = Field(default=None, description="Taxonomy error code if failed")
    execution_time_ms: Optional[float] = Field(default=None, description="Execution duration in milliseconds")


class BaseTool(ABC):
    """Abstract base class for all tools in ForgeAI."""

    @property
    @abstractmethod
    def registration(self) -> ToolRegistration:
        """Returns tool schema and metadata."""
        pass

    @abstractmethod
    async def execute(self, arguments: Dict[str, Any], trace_id: str) -> Any:
        """Executes tool action."""
        pass
