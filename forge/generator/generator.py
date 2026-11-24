"""Declarative agent generator compiling structured requirements and groundability audits into executable AgentDefinitions."""

import uuid
from typing import Dict, List, Optional, Set

from forge.guard.models import GroundabilityReport, GroundabilityStatus
from forge.intake.models import StructuredRequirements
from forge.tools.attachment_guard import ToolAttachmentGuard
from forge.generator.models import (
    AgentDefinition,
    ModelConfig,
    OutputContract,
    RetrievalConfig,
    ToolBinding,
)
from forge.generator.prompt_builder import SystemPromptBuilder


class DeclarativeAgentGenerator:
    """Generates portable, versioned declarative agent definitions enforcing anti-hallucination invariants."""

    TOOL_DESCRIPTIONS: Dict[str, str] = {
        "calculator": "Safe mathematical arithmetic evaluator for calculating totals, allowances, quantities, and rates.",
        "csv_lookup": "Safe tabular catalog search tool to inspect rows, part numbers, and inventory.",
        "current_datetime": "Temporal anchor tool providing current system date, time, and day of week.",
        "public_weather_api": "Keyless public weather forecast tool for temperature, wind, and conditions.",
    }

    @classmethod
    def generate(
        cls,
        requirements: StructuredRequirements,
        groundability_report: GroundabilityReport,
        corpus_file_types: Optional[Set[str]] = None,
        attached_tools: Optional[List[str]] = None,
        model_config: Optional[ModelConfig] = None,
        retrieval_config: Optional[RetrievalConfig] = None,
    ) -> AgentDefinition:
        """Compile requirements and groundability audit into a validated AgentDefinition."""
        file_types = corpus_file_types or set()

        # 1. Determine tools (recommend if not explicitly passed)
        if attached_tools is None:
            tools_to_attach = ToolAttachmentGuard.recommend_tools(requirements, file_types)
        else:
            tools_to_attach = attached_tools

        # 2. Validate tool attachments against policy
        ToolAttachmentGuard.validate_tool_selection(tools_to_attach, requirements, file_types)

        tool_bindings: List[ToolBinding] = [
            ToolBinding(
                tool_name=t,
                description=cls.TOOL_DESCRIPTIONS.get(t, f"Approved tool: {t}"),
            )
            for t in tools_to_attach
        ]

        # 3. Enforce Anti-Hallucination Scope Invariant
        # Only capabilities explicitly classified as SUPPORTED are added to approved_scope
        approved_scope = [
            a.capability
            for a in groundability_report.assessments
            if a.status == GroundabilityStatus.SUPPORTED
        ]

        # All unsupported and partially supported capabilities are strictly routed into refusal boundaries
        unsupported_items = list(groundability_report.unsupported_capabilities)
        combined_refusals = list(dict.fromkeys(requirements.must_refuse_topics + unsupported_items))

        # 4. Synthesize system prompt
        system_prompt = SystemPromptBuilder.build(
            name=requirements.project_name,
            identity=f"an autonomous AI assistant specialized for {requirements.target_audience}",
            purpose=requirements.scope,
            audience=requirements.target_audience,
            tone=requirements.tone,
            approved_scope=approved_scope,
            refusal_boundaries=combined_refusals,
            tools=tool_bindings,
            require_citations=True,
        )

        agent_id = f"agent_{uuid.uuid4().hex[:8]}"

        # 5. Assemble and validate AgentDefinition
        agent_def = AgentDefinition(
            agent_id=agent_id,
            name=requirements.project_name,
            version="1.0.0",
            identity=f"Autonomous assistant for {requirements.target_audience}",
            purpose=requirements.scope,
            system_prompt=system_prompt,
            approved_scope=approved_scope,
            refusal_boundaries=combined_refusals,
            audience=requirements.target_audience,
            tone=requirements.tone,
            retrieval_config=retrieval_config or RetrievalConfig(),
            tools=tool_bindings,
            output_contract=OutputContract(),
            llm_config=model_config or ModelConfig(),
            metadata={
                "brief": requirements.brief,
                "supported_capability_count": len(approved_scope),
                "unsupported_capability_count": len(unsupported_items),
            },
        )

        return agent_def
