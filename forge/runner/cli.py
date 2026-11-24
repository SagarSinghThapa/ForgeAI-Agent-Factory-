"""Interactive CLI chat interface for executing declarative agents."""

import asyncio
from pathlib import Path
import sys
from typing import Optional

from forge.core.logging import get_logger
from forge.generator.models import AgentDefinition
from forge.ingestion.indexer import BM25Index
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool
from forge.tools.registry.weather import PublicWeatherTool

logger = get_logger("forge.runner.cli")


class AgentChatCLI:
    """Console chat runner allowing interactive conversational sessions with any generated agent."""

    def __init__(self, agent_runner: Optional[AgentRunner] = None, *, runner: Optional[AgentRunner] = None):
        self.runner = agent_runner or runner
        if self.runner is None:
            raise ValueError("An AgentRunner instance must be provided to AgentChatCLI.")

    @classmethod
    def from_files(
        cls, agent_def_path: Path, index_path: Path, workspace_root: Optional[Path] = None
    ) -> "AgentChatCLI":
        """Load AgentDefinition and BM25Index from disk and configure the runner."""
        agent_def = AgentDefinition.load(agent_def_path)
        index = BM25Index.load(index_path)
        retriever = HybridRetriever(index=index)

        # Set up gateway with registry tools
        gateway = MCPGateway()
        root = workspace_root or Path.cwd()
        gateway.register_tool(CalculatorTool())
        gateway.register_tool(CSVLookupTool(allowed_root=root))
        gateway.register_tool(CurrentDateTool())
        gateway.register_tool(PublicWeatherTool())

        runner = AgentRunner(
            agent_def=agent_def,
            retriever=retriever,
            gateway=gateway,
            llm_client=None,  # Configured via environment/caller
        )
        return cls(runner)

    async def start(self) -> None:
        """Start interactive conversation loop."""
        agent = self.runner.agent_def
        print("=" * 65)
        print(f"  ForgeAI Agent Runner: {agent.name} (v{agent.version})")
        print(f"  Target Audience: {agent.audience} | Tone: {agent.tone}")
        print(f"  Approved Tools: {[t.tool_name for t in agent.tools]}")
        print("  Commands: '/history', '/tools', '/exit'")
        print("=" * 65)

        while True:
            try:
                user_input = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nSession ended.")
                break

            if not user_input:
                continue

            if user_input.lower() in ["/exit", "exit", "quit"]:
                print("Goodbye!")
                break
            elif user_input.lower() == "/history":
                print("\n--- Conversation History ---")
                for turn in self.runner.conversation_history:
                    print(f"User: {turn['user']}")
                    print(f"Agent: {turn['agent']}\n")
                continue
            elif user_input.lower() == "/tools":
                print(f"\nApproved tools: {[t.tool_name for t in agent.tools]}")
                continue

            trace = await self.runner.run_turn(user_input)
            resp = trace.response

            print(f"\nAgent: {resp.response}")

            if resp.citations:
                print("\n[Citations]")
                for c in resp.citations:
                    loc = f"Page {c.page_number}" if c.page_number else (f"Row {c.row_number}" if c.row_number else "Section")
                    status = "✓ Verified" if c.verified else "⚠ Unverified"
                    print(f"  - {c.filename} ({loc}) [{status}]")

            if resp.tools_called:
                print("\n[Tool Executions]")
                for t in resp.tools_called:
                    print(f"  - {t.tool_name} (in: {t.input_arguments}) -> {t.output} ({t.execution_time_ms:.1f}ms)")
