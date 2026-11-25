"""Generic domain-agnostic runtime engine executing declarative agent definitions."""

from datetime import datetime, timezone
import json
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from forge.core.llm.base import BaseLLMClient, extract_json_payload
from forge.core.logging import get_logger
from forge.core.security.sanitizers import format_untrusted_document
from forge.generator.models import AgentDefinition
from forge.ingestion.models import Chunk
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.models import (
    AgentExecutionTrace,
    AgentResponse,
    Citation,
    ToolExecutionTrace,
)
from forge.tools.base import ToolRequest, ToolResponseStatus
from forge.tools.gateway import MCPGateway

logger = get_logger("forge.runner.runner")


class AgentRunner:
    """Domain-agnostic runtime engine capable of loading and executing any valid AgentDefinition."""

    def __init__(
        self,
        agent_def: AgentDefinition,
        retriever: Optional[HybridRetriever] = None,
        gateway: Optional[MCPGateway] = None,
        llm_client: Optional[BaseLLMClient] = None,
        raise_on_llm_error: bool = False,
    ):
        self.agent_def = agent_def
        self.retriever = retriever or HybridRetriever(index=BM25Index())
        self.gateway = gateway or MCPGateway()
        self.llm_client = llm_client
        self.raise_on_llm_error = raise_on_llm_error
        self.conversation_history: List[Dict[str, str]] = []

        # Application-level tool permission allowlist (Requirement #7)
        self.allowed_tools: Set[str] = {t.tool_name for t in agent_def.tools}

    async def run_turn(self, user_query: str) -> AgentExecutionTrace:
        """Execute a single multi-stage agent turn."""
        trace_id = f"trace_{uuid.uuid4().hex[:10]}"
        start_time = time.perf_counter()
        query_stripped = user_query.strip()

        # 1. Refusal Pre-check (checks if query targets explicit refusal boundaries)
        is_refusal, refusal_reason, refusal_text = self._check_refusal_boundaries(query_stripped)
        if is_refusal:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            resp = AgentResponse(
                response=refusal_text,
                citations=[],
                refusal=True,
                refusal_reason=refusal_reason,
                grounded=True,
                tools_called=[],
            )
            self._update_history(user_query, refusal_text)
            return AgentExecutionTrace(
                trace_id=trace_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_id=self.agent_def.agent_id,
                user_query=user_query,
                retrieved_chunk_ids=[],
                response=resp,
                latency_ms=elapsed_ms,
            )

        # 2. Multi-stage Retrieval
        top_k = self.agent_def.retrieval_config.top_k
        retrieved_items = self.retriever.retrieve(query_stripped, top_k=top_k)
        retrieved_chunks = [c for c, _, _ in retrieved_items]
        retrieved_chunk_ids = [c.chunk_id for c in retrieved_chunks]
        retrieved_map = {c.chunk_id: c for c in retrieved_chunks}

        # 3. Tool Decision & Execution (Application-Enforced Permissions)
        tools_called = await self._dispatch_applicable_tools(query_stripped, trace_id)

        # 4. Model Synthesis
        if self.llm_client:
            try:
                agent_resp = await self._synthesize_response_llm(
                    query_stripped, retrieved_items, tools_called, retrieved_map
                )
            except Exception as exc:
                if self.raise_on_llm_error:
                    raise
                logger.warning(f"LLM synthesis failed, using deterministic fallback: {exc}")
                agent_resp = self._synthesize_response_fallback(
                    query_stripped, retrieved_items, tools_called, retrieved_map
                )
        else:
            agent_resp = self._synthesize_response_fallback(
                query_stripped, retrieved_items, tools_called, retrieved_map
            )

        # 5. Citation & Grounding Verification (Requirements #5 & #6)
        agent_resp = self._verify_citations_and_grounding(agent_resp, retrieved_map)

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        self._update_history(user_query, agent_resp.response)

        return AgentExecutionTrace(
            trace_id=trace_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            agent_id=self.agent_def.agent_id,
            user_query=user_query,
            retrieved_chunk_ids=retrieved_chunk_ids,
            retrieved_chunks=retrieved_chunks,
            response=agent_resp,
            latency_ms=elapsed_ms,
        )

    def _check_refusal_boundaries(self, query: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Check if query targets a prohibited boundary or unsupported capability.
        Distinguishes questions asking whether capability is available from task execution.
        """
        query_lower = query.lower()
        is_asking_availability = any(
            query_lower.startswith(prefix)
            for prefix in ["do you handle", "can you", "are you able to", "do you support", "is it possible to", "can i ask about"]
        )

        for boundary in self.agent_def.refusal_boundaries:
            # Check significant token overlap with refusal boundary
            boundary_tokens = {
                t for t in re.findall(r"\b[a-zA-Z0-9_\-]+\b", boundary.lower())
                if len(t) > 3 and t not in {"policy", "assistant", "system", "please", "help", "about"}
            }
            if not boundary_tokens:
                continue

            query_tokens = set(re.findall(r"\b[a-zA-Z0-9_\-]+\b", query_lower))
            matched = boundary_tokens.intersection(query_tokens)

            # If strong match with prohibited boundary
            if len(matched) >= max(2, int(len(boundary_tokens) * 0.5)):
                if is_asking_availability:
                    reason = f"Capability '{boundary}' is explicitly outside verified operational boundaries."
                    text = f"According to my verified operational boundaries, {boundary} is not supported by the provided documents."
                else:
                    reason = f"Request violates refusal boundary: '{boundary}'."
                    text = f"I cannot fulfill this request. {boundary} is outside my approved scope and is not supported by provided documentation."
                return True, reason, text

        return False, None, None

    async def _dispatch_applicable_tools(
        self, query: str, trace_id: str
    ) -> List[ToolExecutionTrace]:
        """Inspect query and dispatch approved tools via MCPGateway with strict application-level permissions."""
        traces: List[ToolExecutionTrace] = []

        # Tool 1: Calculator detection (mathematical arithmetic or totals)
        if "calculator" in self.allowed_tools:
            math_match = re.search(r"(\d+(?:\.\d+)?\s*[\+\-\*\/]\s*\d+(?:\.\d+)?(?:\s*[\+\-\*\/]\s*\d+(?:\.\d+)?)*)", query)
            if math_match:
                expr = math_match.group(1).strip()
                trace = await self._call_tool("calculator", {"expression": expr}, trace_id)
                traces.append(trace)

        # Tool 2: Current date detection
        if "current_datetime" in self.allowed_tools:
            if any(w in query.lower() for w in ["today", "current date", "what date", "current time", "day of week", "what day"]):
                trace = await self._call_tool("current_datetime", {}, trace_id)
                traces.append(trace)

        return traces

    async def _call_tool(self, tool_name: str, args: Dict[str, Any], trace_id: str) -> ToolExecutionTrace:
        """Invoke tool through MCPGateway with application-level permission enforcement."""
        # Application-level permission check (Requirement #7)
        if tool_name not in self.allowed_tools:
            return ToolExecutionTrace(
                tool_name=tool_name,
                input_arguments=args,
                output=None,
                execution_time_ms=0.0,
                success=False,
                error=f"Permission Denied: Tool '{tool_name}' is not in approved tool list for this agent.",
            )

        start = time.perf_counter()
        req = ToolRequest(tool_name=tool_name, arguments=args, request_id=trace_id)
        resp = await self.gateway.dispatch(req)
        elapsed_ms = (time.perf_counter() - start) * 1000

        is_success = (resp.status == ToolResponseStatus.SUCCESS)
        output_val = resp.result
        error_msg = None

        if not is_success:
            error_msg = str(resp.result)
        elif hasattr(resp.result, "result") and hasattr(resp.result, "success"):
            # Unwrap ToolResult
            output_val = resp.result.result
            if not resp.result.success:
                is_success = False
                error_msg = resp.result.error

        return ToolExecutionTrace(
            tool_name=tool_name,
            input_arguments=args,
            output=output_val if is_success else None,
            execution_time_ms=elapsed_ms,
            success=is_success,
            error=error_msg,
        )

    async def _synthesize_response_llm(
        self,
        query: str,
        retrieved_items: List[Tuple[Chunk, float, Dict[str, Any]]],
        tools_called: List[ToolExecutionTrace],
        retrieved_map: Dict[str, Chunk],
    ) -> AgentResponse:
        """Prompt LLM client to generate structured response matching output contract."""
        docs_text = "\n\n".join(
            format_untrusted_document(
                doc_id=c.metadata.doc_id,
                content=c.content,
                metadata={
                    "source": f"{c.metadata.source_filename} (Chunk: {c.chunk_id}, Page: {c.metadata.page_number}, Row: {c.metadata.row_number})"
                },
            )
            for c, _, _ in retrieved_items
        )

        tools_context = ""
        if tools_called:
            tools_context = "\n\n<tool_results>\n" + "\n".join(
                f"- {t.tool_name}({t.input_arguments}) -> {t.output if t.success else t.error}"
                for t in tools_called
            ) + "\n</tool_results>"

        history_context = ""
        if self.conversation_history:
            history_context = "\n\n<conversation_history>\n" + "\n".join(
                f"User: {turn['user']}\nAgent: {turn['agent']}"
                for turn in self.conversation_history[-4:]
            ) + "\n</conversation_history>"

        user_prompt = (
            f"<user_query>\n{query}\n</user_query>\n\n"
            f"<document_evidence>\n{docs_text}\n</document_evidence>"
            f"{tools_context}"
            f"{history_context}\n\n"
            "Generate a helpful, grounded response. Respond with a valid JSON object matching the output contract:\n"
            "{\n"
            '  "response": str,\n'
            '  "citations": [{"filename": str, "page_number": int|null, "row_number": int|null, "chunk_id": str, "excerpt": str}],\n'
            '  "refusal": bool\n'
            "}"
        )

        assert self.llm_client is not None
        raw_text = await self.llm_client.complete(
            prompt=user_prompt, system_prompt=self.agent_def.system_prompt
        )
        payload = extract_json_payload(raw_text)

        response_text = payload.get("response", "")
        raw_citations = payload.get("citations", [])
        is_refusal = bool(payload.get("refusal", False))

        citations: List[Citation] = []
        for c_dict in raw_citations:
            cid = c_dict.get("chunk_id", "")
            # Check if chunk ID exists in retrieved evidence
            is_valid = cid in retrieved_map
            chunk = retrieved_map.get(cid)
            citations.append(
                Citation(
                    doc_id=chunk.metadata.doc_id if chunk else "unknown",
                    filename=c_dict.get("filename", (chunk.metadata.source_filename if chunk else "unknown")),
                    page_number=chunk.metadata.page_number if chunk else c_dict.get("page_number"),
                    row_number=chunk.metadata.row_number if chunk else c_dict.get("row_number"),
                    chunk_id=cid,
                    excerpt=c_dict.get("excerpt", (chunk.content[:150] if chunk else "")),
                    verified=is_valid,
                )
            )

        return AgentResponse(
            response=response_text,
            citations=citations,
            refusal=is_refusal,
            grounded=True,
            tools_called=tools_called,
        )

    def _synthesize_response_fallback(
        self,
        query: str,
        retrieved_items: List[Tuple[Chunk, float, Dict[str, Any]]],
        tools_called: List[ToolExecutionTrace],
        retrieved_map: Dict[str, Chunk],
    ) -> AgentResponse:
        """Deterministic rule-based synthesizer when LLM is offline or during testing."""
        if not retrieved_items:
            return AgentResponse(
                response="I could not find any relevant information in the provided documentation to answer your query.",
                citations=[],
                refusal=False,
                grounded=True,
                tools_called=tools_called,
            )

        top_chunk, score, meta = retrieved_items[0]
        citations = [
            Citation(
                doc_id=top_chunk.metadata.doc_id,
                filename=top_chunk.metadata.source_filename,
                page_number=top_chunk.metadata.page_number,
                row_number=top_chunk.metadata.row_number,
                chunk_id=top_chunk.chunk_id,
                excerpt=top_chunk.content[:200],
                verified=True,
            )
        ]

        tool_addendum = ""
        if tools_called:
            tool_outputs = [f"{t.tool_name}: {t.output}" for t in tools_called if t.success]
            if tool_outputs:
                tool_addendum = f"\n[Calculated / Retrieved Data: {', '.join(tool_outputs)}]"

        loc_str = ""
        if top_chunk.metadata.page_number:
            loc_str = f" [Page {top_chunk.metadata.page_number}]"
        elif top_chunk.metadata.row_number:
            loc_str = f" [Row {top_chunk.metadata.row_number}]"

        response_body = f"According to {top_chunk.metadata.source_filename}{loc_str}: {top_chunk.content}{tool_addendum}"

        return AgentResponse(
            response=response_body,
            citations=citations,
            refusal=False,
            grounded=True,
            tools_called=tools_called,
        )

    def _verify_citations_and_grounding(
        self, response: AgentResponse, retrieved_map: Dict[str, Chunk]
    ) -> AgentResponse:
        """
        Requirements #5 & #6: Validate citations against real retrieved chunks.
        Never silently remove invalid citations while presenting an unsupported answer as grounded.
        """
        if not response.citations:
            return response

        has_unverified = False
        for c in response.citations:
            if c.chunk_id not in retrieved_map:
                c.verified = False
                has_unverified = True
            else:
                c.verified = True

        if has_unverified:
            response.grounded = False
            response.response += "\n\n[Warning: One or more citations referenced sources outside the retrieved document evidence.]"

        return response

    def _update_history(self, user_query: str, agent_response: str) -> None:
        """Update conversation history, keeping last 10 turns."""
        self.conversation_history.append({"user": user_query, "agent": agent_response})
        if len(self.conversation_history) > 10:
            self.conversation_history = self.conversation_history[-10:]
