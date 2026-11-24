"""Automated unit tests for Declarative Agent Generator, prompt synthesis, and schema contracts."""

from pathlib import Path
import pytest

from forge.generator.generator import DeclarativeAgentGenerator
from forge.generator.models import AgentDefinition, ModelConfig
from forge.guard.models import (
    CapabilityAssessment,
    GroundabilityReport,
    GroundabilityStatus,
    RequirementEvidence,
)
from forge.intake.models import StructuredRequirements
from forge.tools.attachment_guard import ToolAttachmentViolationError


def create_mock_report() -> GroundabilityReport:
    """Build sample groundability report with 2 supported, 1 partial, and 1 unsupported capability."""
    assessments = [
        CapabilityAssessment(
            capability="Annual leave policy for Singapore employees",
            status=GroundabilityStatus.SUPPORTED,
            evidence=[
                RequirementEvidence(
                    doc_id="doc_hr_01",
                    filename="hr_leave.pdf",
                    page_number=1,
                    chunk_id="chunk_01",
                    text_snippet="18 days of paid annual leave",
                    bm25_score=4.5,
                )
            ],
            confidence=0.95,
            reasoning="Direct document match",
        ),
        CapabilityAssessment(
            capability="Calculate remaining leave balance for current year",
            status=GroundabilityStatus.SUPPORTED,
            evidence=[
                RequirementEvidence(
                    doc_id="doc_hr_01",
                    filename="hr_leave.pdf",
                    page_number=1,
                    chunk_id="chunk_01",
                    text_snippet="Leave balances are prorated by month",
                    bm25_score=3.8,
                )
            ],
            confidence=0.88,
            reasoning="Direct document match",
        ),
        CapabilityAssessment(
            capability="Submarine reactor emergency cooling procedure",
            status=GroundabilityStatus.UNSUPPORTED,
            evidence=[],
            confidence=1.0,
            reasoning="No evidence in documents",
            missing_evidence="Complete absence of nuclear/submarine text",
        ),
    ]

    return GroundabilityReport(
        total_capabilities=3,
        supported_count=2,
        partially_supported_count=0,
        unsupported_count=1,
        all_supported=False,
        assessments=assessments,
        unsupported_capabilities=["Submarine reactor emergency cooling procedure"],
    )


def test_generator_enforces_anti_hallucination():
    """Verify supported capabilities become approved scope, while unsupported capabilities become refusal boundaries."""
    reqs = StructuredRequirements(
        project_name="HR Leave Policy Assistant",
        brief="Build an HR assistant for leave policies.",
        scope="Help employees understand annual leave and calculate balances.",
        target_audience="Singapore employees",
        tone="Professional and helpful",
        must_answer_topics=[
            "Annual leave policy for Singapore employees",
            "Calculate remaining leave balance for current year",
            "Submarine reactor emergency cooling procedure",
        ],
        must_refuse_topics=["Legal liability", "Personal medical diagnoses"],
    )

    report = create_mock_report()

    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"pdf", "docx"},
    )

    assert isinstance(agent_def, AgentDefinition)
    # Anti-Hallucination check 1: Approved scope contains ONLY supported items
    assert len(agent_def.approved_scope) == 2
    assert "Annual leave policy for Singapore employees" in agent_def.approved_scope
    assert "Calculate remaining leave balance for current year" in agent_def.approved_scope
    assert "Submarine reactor emergency cooling procedure" not in agent_def.approved_scope

    # Anti-Hallucination check 2: Refusal boundaries contain unsupported items
    assert "Submarine reactor emergency cooling procedure" in agent_def.refusal_boundaries
    assert "Legal liability" in agent_def.refusal_boundaries

    # System prompt checks
    assert "APPROVED OPERATIONAL SCOPE" in agent_def.system_prompt
    assert "MANDATORY REFUSAL BOUNDARIES" in agent_def.system_prompt
    assert "Submarine reactor emergency cooling procedure" in agent_def.system_prompt
    assert "<untrusted_document>" in agent_def.system_prompt


def test_generator_tool_attachment_policy():
    """Verify generator validates tool attachment and rejects unjustified tools."""
    reqs = StructuredRequirements(
        project_name="HR Assistant",
        brief="HR policies only.",
        scope="Answer policy questions.",
        target_audience="Staff",
        tone="Professional",
        must_answer_topics=["Annual leave"],
        must_refuse_topics=[],
    )
    report = create_mock_report()

    # Attempt to attach weather tool to HR assistant -> must raise violation
    with pytest.raises(ToolAttachmentViolationError, match="public_weather_api"):
        DeclarativeAgentGenerator.generate(
            requirements=reqs,
            groundability_report=report,
            corpus_file_types={"pdf"},
            attached_tools=["public_weather_api"],
        )


def test_agent_definition_json_persistence(tmp_path: Path):
    """Verify save and load round-trip works without losing data or requiring manual prompt editing."""
    reqs = StructuredRequirements(
        project_name="Test Agent",
        brief="Test brief",
        scope="Test scope",
        target_audience="Engineers",
        tone="Objective",
        must_answer_topics=["Annual leave policy for Singapore employees"],
        must_refuse_topics=["Prohibited topic"],
    )
    report = create_mock_report()

    agent_def = DeclarativeAgentGenerator.generate(
        requirements=reqs,
        groundability_report=report,
        corpus_file_types={"pdf"},
    )

    save_path = tmp_path / "agent_definition.json"
    agent_def.save(save_path)
    assert save_path.exists()

    loaded_def = AgentDefinition.load(save_path)
    assert loaded_def.agent_id == agent_def.agent_id
    assert loaded_def.name == agent_def.name
    assert loaded_def.approved_scope == agent_def.approved_scope
    assert loaded_def.refusal_boundaries == agent_def.refusal_boundaries
    assert loaded_def.system_prompt == agent_def.system_prompt
    assert loaded_def.llm_config.model == "llama3.2:3b"
