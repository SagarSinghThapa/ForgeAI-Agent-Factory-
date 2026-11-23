import asyncio
import json
import time
from typing import Dict, Optional
from jsonschema import Draft7Validator, ValidationError as JsonSchemaValidationError

from forge.core.errors import ErrorTaxonomy
from forge.core.logging import StructuredLogger
from forge.tools.base import BaseTool, ToolRegistration, ToolRequest, ToolResponse, ToolResponseStatus

MAX_MCP_ARGUMENT_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB payload limit


class MCPGateway:
    """
    Tool execution gateway adapted from Orchestra.
    Manages tool registration, JSON schema validation, payload bounds, timeouts, and logging.
    """

    def __init__(self, execution_timeout_seconds: float = 30.0):
        self._tools: Dict[str, BaseTool] = {}
        self.logger = StructuredLogger("mcp-gateway")
        self.execution_timeout_seconds = execution_timeout_seconds

    def register_tool(self, tool: BaseTool) -> None:
        name = tool.registration.name
        self._tools[name] = tool
        self.logger.info(f"Registered tool: {name}")

    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        return self._tools.get(tool_name)

    def list_tools(self) -> list[ToolRegistration]:
        return [tool.registration for tool in self._tools.values()]

    async def dispatch(self, request: ToolRequest) -> ToolResponse:
        trace_id = request.request_id
        tool_name = request.tool_name
        start_time = time.perf_counter()

        # 1. Type validation
        if not isinstance(request.arguments, dict):
            return ToolResponse(
                status=ToolResponseStatus.ERROR,
                error_code=ErrorTaxonomy.VALIDATION_INPUT.value,
                result="Invalid arguments: arguments must be a dictionary/object.",
            )

        # 2. Payload size check
        try:
            arg_bytes = len(json.dumps(request.arguments).encode("utf-8"))
            if arg_bytes > MAX_MCP_ARGUMENT_SIZE_BYTES:
                return ToolResponse(
                    status=ToolResponseStatus.ERROR,
                    error_code=ErrorTaxonomy.VALIDATION_INPUT.value,
                    result=f"Argument payload ({arg_bytes} bytes) exceeds {MAX_MCP_ARGUMENT_SIZE_BYTES} bytes limit.",
                )
        except Exception as e:
            return ToolResponse(
                status=ToolResponseStatus.ERROR,
                error_code=ErrorTaxonomy.VALIDATION_INPUT.value,
                result=f"Failed to serialize arguments for size check: {e}",
            )

        # 3. Tool lookup
        if tool_name not in self._tools:
            return ToolResponse(
                status=ToolResponseStatus.ERROR,
                error_code=ErrorTaxonomy.VALIDATION_INPUT.value,
                result=f"Tool not registered: '{tool_name}'",
            )

        tool = self._tools[tool_name]

        # 4. JSON Schema validation
        try:
            validator = Draft7Validator(tool.registration.input_schema)
            validator.validate(request.arguments)
        except JsonSchemaValidationError as e:
            return ToolResponse(
                status=ToolResponseStatus.ERROR,
                error_code=ErrorTaxonomy.VALIDATION_INPUT.value,
                result=f"Schema validation failed: {e.message}",
            )

        # 5. Execution with timeout control
        try:
            result = await asyncio.wait_for(
                tool.execute(request.arguments, trace_id=trace_id),
                timeout=self.execution_timeout_seconds,
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            return ToolResponse(
                status=ToolResponseStatus.SUCCESS,
                result=result,
                execution_time_ms=elapsed_ms,
            )

        except asyncio.TimeoutError:
            return ToolResponse(
                status=ToolResponseStatus.ERROR,
                error_code=ErrorTaxonomy.TIMEOUT.value,
                result=f"Tool execution timed out after {self.execution_timeout_seconds}s.",
            )
        except Exception as e:
            return ToolResponse(
                status=ToolResponseStatus.ERROR,
                error_code=ErrorTaxonomy.INTERNAL_ERROR.value,
                result=f"Tool execution failed: {e}",
            )
