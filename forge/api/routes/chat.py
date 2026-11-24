"""FastAPI route handler for live interactive chat turns with generated agents."""

import logging
from pathlib import Path
from typing import Dict, Optional
from fastapi import APIRouter, HTTPException, status

from forge.api.manager import execution_manager
from forge.api.models import ChatTurnRequest, ChatTurnResponse, CitationModel
from forge.core.llm.factory import get_active_llm_client
from forge.generator.models import AgentDefinition
from forge.ingestion.indexer import BM25Index
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool

logger = logging.getLogger(__name__)

router = APIRouter()

# In-memory cache of initialized runners to avoid index re-loading latency
_runner_cache: Dict[str, AgentRunner] = {}


def _get_or_create_runner(run_id: str, run_dir: Path) -> AgentRunner:
    """Retrieve cached runner or initialize a new one from runnable_agent/ bundle."""
    clean_id = execution_manager.sanitize_run_id(run_id)
    if clean_id in _runner_cache:
        return _runner_cache[clean_id]

    runnable_dir = run_dir / "runnable_agent"
    agent_def_path = runnable_dir / "agent_definition.json"
    index_path = runnable_dir / "index.json"

    if not agent_def_path.exists() or not index_path.exists():
        # Fallback to final agent def and root index if runnable bundle not assembled
        agent_def_path = run_dir / "agent_definition_final.json"
        if not agent_def_path.exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Agent definition not yet ready for run '{run_id}'. Run must complete synthesis stage first.",
            )

    try:
        agent_def = AgentDefinition.load(agent_def_path)
        index = BM25Index.load(index_path)
        retriever = HybridRetriever(index=index)

        # Initialize tool gateway with approved safe tools
        gateway = MCPGateway()
        gateway.register_tool(CalculatorTool())
        gateway.register_tool(CSVLookupTool(allowed_root=run_dir))
        gateway.register_tool(CurrentDateTool())

        # Inject active LLM client (Ollama or Nemotron) if available; runner handles graceful fallback
        llm_client = get_active_llm_client(preferred_model=agent_def.llm_config.model if agent_def.llm_config else None)

        runner = AgentRunner(
            agent_def=agent_def,
            retriever=retriever,
            gateway=gateway,
            llm_client=llm_client,
        )
        _runner_cache[clean_id] = runner
        return runner
    except Exception as e:
        logger.error(f"Failed to instantiate agent runner for {run_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not load runnable agent bundle: {e}",
        )


@router.post("/runs/{run_id}/chat", response_model=ChatTurnResponse)
async def chat_with_agent(run_id: str, req: ChatTurnRequest) -> ChatTurnResponse:
    """Execute a live conversation turn with the generated agent for a specific run."""
    run_dir = execution_manager.locate_run_dir(run_id)
    if not run_dir:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found.",
        )

    if not req.query or not req.query.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query cannot be empty.",
        )

    runner = _get_or_create_runner(run_id, run_dir)

    try:
        # Execute turn through full retrieval, tool dispatch, grounding verification, and refusal check
        trace = await runner.run_turn(req.query.strip())
        agent_resp = trace.response

        # Convert citations to API model
        citations_list = []
        for c in agent_resp.citations:
            citations_list.append(
                CitationModel(
                    doc_id=c.doc_id,
                    filename=c.filename,
                    chunk_id=c.chunk_id,
                    page_number=c.page_number,
                    row_number=c.row_number,
                    excerpt=c.excerpt,
                    verified=c.verified,
                )
            )

        return ChatTurnResponse(
            response=agent_resp.response,
            citations=citations_list,
            refusal=agent_resp.refusal,
            refusal_reason=agent_resp.refusal_reason,
            latency_ms=trace.latency_ms,
            tools_called=agent_resp.tools_called,
            grounded=agent_resp.grounded,
        )
    except Exception as e:
        logger.error(f"Error executing agent turn for {run_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Execution error during agent turn: {e}",
        )
