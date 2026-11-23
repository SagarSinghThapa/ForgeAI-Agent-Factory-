import asyncio
import pytest
from typing import Any, Dict

from forge.tools.base import BaseTool, ToolRegistration
from forge.tools.gateway import MCPGateway, ToolRequest, ToolResponseStatus
from forge.core.errors import ErrorTaxonomy


class DummyEchoTool(BaseTool):
    @property
    def registration(self) -> ToolRegistration:
        return ToolRegistration(
            name="echo_tool",
            description="Echoes input back",
            input_schema={
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "repeat": {"type": "integer", "minimum": 1},
                },
                "required": ["text"],
            },
        )

    async def execute(self, arguments: Dict[str, Any], trace_id: str) -> Any:
        text = arguments["text"]
        repeat = arguments.get("repeat", 1)
        return text * repeat


class SlowTool(BaseTool):
    @property
    def registration(self) -> ToolRegistration:
        return ToolRegistration(
            name="slow_tool",
            description="Deliberately slow tool",
            input_schema={"type": "object"},
        )

    async def execute(self, arguments: Dict[str, Any], trace_id: str) -> Any:
        await asyncio.sleep(2.0)
        return "finished"


@pytest.mark.asyncio
async def test_mcp_gateway_successful_dispatch():
    gateway = MCPGateway(execution_timeout_seconds=5.0)
    gateway.register_tool(DummyEchoTool())

    req = ToolRequest(
        tool_name="echo_tool",
        arguments={"text": "ForgeAI ", "repeat": 2},
        request_id="req-123",
    )
    resp = await gateway.dispatch(req)

    assert resp.status == ToolResponseStatus.SUCCESS
    assert resp.result == "ForgeAI ForgeAI "
    assert resp.execution_time_ms is not None


@pytest.mark.asyncio
async def test_mcp_gateway_invalid_schema():
    gateway = MCPGateway(execution_timeout_seconds=5.0)
    gateway.register_tool(DummyEchoTool())

    # Missing required 'text'
    req = ToolRequest(
        tool_name="echo_tool",
        arguments={"repeat": 2},
        request_id="req-456",
    )
    resp = await gateway.dispatch(req)
    assert resp.status == ToolResponseStatus.ERROR
    assert resp.error_code == ErrorTaxonomy.VALIDATION_INPUT.value
    assert "Schema validation failed" in resp.result


@pytest.mark.asyncio
async def test_mcp_gateway_unregistered_tool():
    gateway = MCPGateway(execution_timeout_seconds=5.0)
    req = ToolRequest(
        tool_name="non_existent",
        arguments={},
        request_id="req-789",
    )
    resp = await gateway.dispatch(req)
    assert resp.status == ToolResponseStatus.ERROR
    assert "Tool not registered" in resp.result


@pytest.mark.asyncio
async def test_mcp_gateway_timeout_enforcement():
    gateway = MCPGateway(execution_timeout_seconds=0.1)  # Strict 100ms timeout
    gateway.register_tool(SlowTool())

    req = ToolRequest(
        tool_name="slow_tool",
        arguments={},
        request_id="req-timeout",
    )
    resp = await gateway.dispatch(req)
    assert resp.status == ToolResponseStatus.ERROR
    assert resp.error_code == ErrorTaxonomy.TIMEOUT.value
    assert "timed out" in resp.result


@pytest.mark.asyncio
async def test_mcp_gateway_payload_size_limit():
    gateway = MCPGateway()
    huge_arguments = {"data": "A" * (6 * 1024 * 1024)}  # 6 MB (exceeds 5MB limit)

    req = ToolRequest(
        tool_name="echo_tool",
        arguments=huge_arguments,
        request_id="req-huge",
    )
    resp = await gateway.dispatch(req)
    assert resp.status == ToolResponseStatus.ERROR
    assert "exceeds" in resp.result
