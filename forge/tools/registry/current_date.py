"""Temporal anchor tool providing current datetime and day of week."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pydantic import Field

from forge.tools.base import BaseTool, ToolParameterSchema, ToolResult


class CurrentDateInput(ToolParameterSchema):
    """Input parameters for current datetime lookup."""

    timezone_name: Optional[str] = Field(
        default="UTC", description="Target timezone name (e.g. 'UTC', 'GMT')"
    )


class CurrentDateTool(BaseTool):
    """Provides current date, time, and day-of-week context to ground time-sensitive queries."""

    name: str = "current_datetime"
    description: str = "Retrieve the current system date, time, day of week, and ISO-8601 timestamp."
    input_schema = CurrentDateInput

    async def _execute_impl(self, arguments: Dict[str, Any]) -> ToolResult:
        now = datetime.now(timezone.utc)
        return ToolResult(
            success=True,
            result={
                "iso": now.isoformat(),
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M:%S UTC"),
                "day_of_week": now.strftime("%A"),
                "year": now.year,
                "timezone": "UTC",
            },
        )
