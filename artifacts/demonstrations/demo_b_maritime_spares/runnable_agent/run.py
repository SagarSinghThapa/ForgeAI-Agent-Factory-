"""Standalone launcher for executing the generated agent."""

import asyncio
from pathlib import Path
from forge.generator.models import AgentDefinition
from forge.ingestion.indexer import BM25Index
from forge.retrieval.hybrid import HybridRetriever
from forge.runner.cli import AgentChatCLI
from forge.runner.runner import AgentRunner
from forge.tools.gateway import MCPGateway
from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.current_date import CurrentDateTool

async def main():
    base_dir = Path(__file__).parent
    agent_def = AgentDefinition.load(base_dir / 'agent_definition.json')
    index = BM25Index.load(base_dir / 'index.json')
    retriever = HybridRetriever(index=index)
    gateway = MCPGateway()
    gateway.register_tool(CalculatorTool())
    gateway.register_tool(CSVLookupTool(allowed_root=base_dir.parent))
    gateway.register_tool(CurrentDateTool())
    runner = AgentRunner(agent_def=agent_def, retriever=retriever, gateway=gateway)
    cli = AgentChatCLI(runner=runner)
    await cli.start()

if __name__ == '__main__':
    asyncio.run(main())
