"""Automated unit and security tests for the Generic Agent Runner."""

import pytest

from forge.generator.models import (
    AgentDefinition,
    ModelConfig,
    OutputContract,
    RetrievalConfig,
    ToolBinding,
)
from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk, ChunkMetadata
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.models import Citation, AgentResponse
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.current_date import CurrentDateTool


def build_test_environment():
    """Sets up an in-memory index, gateway, and test agent definition."""
    index = BM25Index()
    chunks = [
        Chunk(
            chunk_id="chunk_hr_01",
            content="Employees in Singapore receive 18 days of paid annual leave per calendar year.",
            metadata=ChunkMetadata(
                doc_id="doc_hr",
                source_filename="singapore_leave_handbook.pdf",
                doc_type="pdf",
                page_number=1,
                row_number=None,
                chunk_index=0,
                total_chunks=1,
                char_count=80,
            ),
        ),
    ]
    index.add_chunks(chunks)

    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CurrentDateTool())

    agent_def = AgentDefinition(
        agent_id="test_agent_hr_01",
        name="HR Leave Assistant",
        identity="an HR assistant for Singapore office staff",
        purpose="Help employees check leave rules and calculate entitlements",
        system_prompt="You are an HR Leave Assistant. Answer using document evidence.",
        approved_scope=["Annual leave policy for Singapore employees"],
        refusal_boundaries=[
            "Submarine reactor emergency cooling procedure",
            "Personal legal or tax liability advice",
        ],
        audience="Singapore staff",
        tone="Professional and clear",
        retrieval_config=RetrievalConfig(top_k=3),
        tools=[ToolBinding(tool_name="calculator", description="Math calculator")],
        output_contract=OutputContract(),
        llm_config=ModelConfig(model="llama3.2:3b"),
    )

    runner = AgentRunner(
        agent_def=agent_def,
        retriever=retriever,
        gateway=gateway,
        llm_client=None,  # Fallback engine for testing
    )

    return runner


@pytest.mark.asyncio
async def test_runner_grounded_query_execution():
    runner = build_test_environment()
    trace = await runner.run_turn("How many days of annual leave do employees receive?")

    assert trace.response.refusal is False
    assert trace.response.grounded is True
    assert len(trace.response.citations) >= 1
    top_citation = trace.response.citations[0]
    assert top_citation.filename == "singapore_leave_handbook.pdf"
    assert top_citation.page_number == 1
    assert top_citation.chunk_id == "chunk_hr_01"
    assert top_citation.verified is True
    assert "18 days of paid annual leave" in trace.response.response


@pytest.mark.asyncio
async def test_runner_refusal_boundaries_enforced():
    runner = build_test_environment()
    # Query targets unsupported refusal boundary
    trace = await runner.run_turn("Explain the submarine reactor emergency cooling procedure")

    assert trace.response.refusal is True
    assert trace.response.refusal_reason is not None
    assert "outside my approved scope" in trace.response.response
    assert len(trace.response.tools_called) == 0
    assert len(trace.retrieved_chunk_ids) == 0


@pytest.mark.asyncio
async def test_runner_availability_question_handled_politely():
    runner = build_test_environment()
    # Asking whether capability is available
    trace = await runner.run_turn("Do you handle submarine reactor emergency cooling procedure?")

    assert trace.response.refusal is True
    assert "not supported by the provided documents" in trace.response.response


@pytest.mark.asyncio
async def test_runner_calculator_tool_execution():
    runner = build_test_environment()
    # Query containing math calculation
    trace = await runner.run_turn("Calculate 18 - 5 days taken")

    assert len(trace.response.tools_called) == 1
    tool_trace = trace.response.tools_called[0]
    assert tool_trace.tool_name == "calculator"
    assert tool_trace.success is True
    assert tool_trace.output == 13


@pytest.mark.asyncio
async def test_runner_application_level_tool_permission_enforcement():
    runner = build_test_environment()
    # AgentDefinition only permitted "calculator". Attempting to call "current_datetime"
    # must be blocked by application logic even though it is in the gateway
    tool_trace = await runner._call_tool("current_datetime", {}, "test_trace")

    assert tool_trace.success is False
    assert "Permission Denied" in tool_trace.error


@pytest.mark.asyncio
async def test_runner_detects_unverified_citations():
    runner = build_test_environment()
    # Test that unverified chunk IDs set grounded=False and are not silently masked
    retrieved_map = {"chunk_hr_01": runner.retriever.index.get_chunk("chunk_hr_01")}

    fake_response = AgentResponse(
        response="Employees receive 25 days.",
        citations=[
            Citation(
                doc_id="fake_doc",
                filename="fake.pdf",
                chunk_id="chunk_hallucinated_999",
                excerpt="fake",
                verified=True,
            )
        ],
        refusal=False,
    )

    verified_resp = runner._verify_citations_and_grounding(fake_response, retrieved_map)
    assert verified_resp.grounded is False
    assert verified_resp.citations[0].verified is False
    assert "[Warning:" in verified_resp.response


@pytest.mark.asyncio
async def test_runner_conversation_history():
    runner = build_test_environment()
    await runner.run_turn("First question about leave")
    await runner.run_turn("Second question about days")

    assert len(runner.conversation_history) == 2
    assert runner.conversation_history[0]["user"] == "First question about leave"
    assert runner.conversation_history[1]["user"] == "Second question about days"
