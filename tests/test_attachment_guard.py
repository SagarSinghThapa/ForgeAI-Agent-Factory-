"""Automated unit tests for Tool Attachment Guard."""

import pytest

from forge.intake.models import StructuredRequirements
from forge.tools.attachment_guard import (
    ToolAttachmentGuard,
    ToolAttachmentViolationError,
)


def create_hr_requirements() -> StructuredRequirements:
    return StructuredRequirements(
        project_name="HR Leave Policy Assistant",
        brief="Build an HR assistant for leave policies and annual allowance dates.",
        scope="Answer employee leave questions and compute leave entitlements.",
        target_audience="Singapore employees",
        tone="Professional and clear",
        must_answer_topics=[
            "Annual leave days per calendar year",
            "Maternity leave eligibility deadlines",
            "Calculate remaining leave balance",
        ],
        must_refuse_topics=["Legal advice", "Salary negotiation"],
    )


def create_maritime_requirements() -> StructuredRequirements:
    return StructuredRequirements(
        project_name="Maritime Spares Assistant",
        brief="Create an assistant for vessel chief engineers to check catalog parts and port weather.",
        scope="Inspect spare parts catalog CSV and check port weather forecasts.",
        target_audience="Vessel engineers",
        tone="Technical and concise",
        must_answer_topics=[
            "Check stock and price in parts catalog",
            "Calculate total cost for bulk valve order",
            "Check port weather and sea conditions for delivery",
        ],
        must_refuse_topics=["Price negotiation"],
    )


def test_attachment_guard_rejects_weather_on_hr():
    """Verify attaching weather tool to HR assistant fails with ToolAttachmentViolationError."""
    reqs = create_hr_requirements()
    attached = ["calculator", "current_datetime", "public_weather_api"]

    with pytest.raises(ToolAttachmentViolationError, match="public_weather_api"):
        ToolAttachmentGuard.validate_tool_selection(
            attached_tools=attached,
            requirements=reqs,
            corpus_file_types={"pdf", "docx"},
        )


def test_attachment_guard_accepts_justified_hr_tools():
    """Verify justified calculator and date tools pass on HR requirements."""
    reqs = create_hr_requirements()
    attached = ["calculator", "current_datetime"]

    # Should pass without error
    ToolAttachmentGuard.validate_tool_selection(
        attached_tools=attached,
        requirements=reqs,
        corpus_file_types={"pdf", "docx"},
    )


def test_attachment_guard_accepts_weather_on_maritime():
    """Verify attaching weather tool to maritime voyage assistant succeeds."""
    reqs = create_maritime_requirements()
    attached = ["csv_lookup", "calculator", "public_weather_api"]

    # Should pass because maritime requirements explicitly specify weather and catalog
    ToolAttachmentGuard.validate_tool_selection(
        attached_tools=attached,
        requirements=reqs,
        corpus_file_types={"csv", "pdf"},
    )


def test_attachment_guard_rejects_unregistered_tool():
    """Verify attaching an unregistered arbitrary tool fails immediately."""
    reqs = create_hr_requirements()
    attached = ["arbitrary_terminal_exec"]

    with pytest.raises(ToolAttachmentViolationError, match="not registered"):
        ToolAttachmentGuard.validate_tool_selection(
            attached_tools=attached,
            requirements=reqs,
            corpus_file_types={"pdf"},
        )


def test_recommend_tools_hr():
    """Verify tool recommender selects only justified tools for HR."""
    reqs = create_hr_requirements()
    recommended = ToolAttachmentGuard.recommend_tools(
        requirements=reqs,
        corpus_file_types={"pdf", "docx"},
    )

    assert "calculator" in recommended
    assert "current_datetime" in recommended
    assert "public_weather_api" not in recommended
    assert "csv_lookup" not in recommended


def test_recommend_tools_maritime():
    """Verify tool recommender selects justified tools for maritime."""
    reqs = create_maritime_requirements()
    recommended = ToolAttachmentGuard.recommend_tools(
        requirements=reqs,
        corpus_file_types={"csv", "pdf"},
    )

    assert "csv_lookup" in recommended
    assert "calculator" in recommended
    assert "public_weather_api" in recommended
