"""Tool attachment policy guard enforcing justification rules against requirements."""

from typing import List, Set
from forge.core.errors import ForgeBaseException, ErrorTaxonomy
from forge.intake.models import StructuredRequirements


class ToolAttachmentViolationError(ForgeBaseException):
    """Raised when an unjustified tool is attached to an agent specification."""

    def __init__(self, message: str):
        super().__init__(message, code=ErrorTaxonomy.SECURITY_VIOLATION)


class ToolAttachmentGuard:
    """Enforces the strict tool selection policy (TOOL-03): tools must be justified by requirements."""

    VALID_TOOLS = {"csv_lookup", "calculator", "current_datetime", "public_weather_api"}

    @classmethod
    def validate_tool_selection(
        cls,
        attached_tools: List[str],
        requirements: StructuredRequirements,
        corpus_file_types: Set[str],
    ) -> None:
        """Validate that each attached tool is justified. Raises ToolAttachmentViolationError if unjustified."""
        combined_text = (
            f"{requirements.scope} "
            f"{' '.join(requirements.must_answer_topics)} "
            f"{requirements.brief}"
        ).lower()

        for tool in attached_tools:
            if tool not in cls.VALID_TOOLS:
                raise ToolAttachmentViolationError(
                    f"Tool '{tool}' is not registered in the safe tool registry. Valid tools: {cls.VALID_TOOLS}"
                )

            if tool == "csv_lookup":
                has_csv = "csv" in corpus_file_types
                mentions_tabular = any(
                    w in combined_text
                    for w in ["csv", "table", "catalog", "catalogue", "parts", "inventory", "stock", "lookup"]
                )
                if not (has_csv or mentions_tabular):
                    raise ToolAttachmentViolationError(
                        "Tool 'csv_lookup' is not justified: no CSV documents exist in corpus and "
                        "requirements do not describe catalog or tabular lookups."
                    )

            elif tool == "calculator":
                mentions_quant = any(
                    w in combined_text
                    for w in [
                        "calculate", "computation", "price", "cost", "sum", "total",
                        "math", "rate", "allowance", "hours", "stock", "quantity",
                    ]
                )
                if not mentions_quant:
                    raise ToolAttachmentViolationError(
                        "Tool 'calculator' is not justified: requirements contain no numerical, "
                        "pricing, or calculation responsibilities."
                    )

            elif tool == "current_datetime":
                mentions_time = any(
                    w in combined_text
                    for w in [
                        "date", "today", "current", "deadline", "time", "probation",
                        "schedule", "calendar", "year", "validity", "period", "leave",
                    ]
                )
                if not mentions_time:
                    raise ToolAttachmentViolationError(
                        "Tool 'current_datetime' is not justified: requirements contain no temporal "
                        "or date-sensitive requirements."
                    )

            elif tool == "public_weather_api":
                mentions_weather = any(
                    w in combined_text
                    for w in [
                        "weather", "forecast", "temperature", "climate", "voyage", "sea condition",
                        "port weather", "wind", "storm", "meteorological",
                    ]
                )
                if not mentions_weather:
                    raise ToolAttachmentViolationError(
                        "Tool 'public_weather_api' is not justified: requirements contain no weather, "
                        "voyage condition, or meteorological responsibilities."
                    )

    @classmethod
    def recommend_tools(
        cls,
        requirements: StructuredRequirements,
        corpus_file_types: Set[str],
    ) -> List[str]:
        """Automatically determines justified tools for a given requirements contract."""
        combined_text = (
            f"{requirements.scope} "
            f"{' '.join(requirements.must_answer_topics)} "
            f"{requirements.brief}"
        ).lower()

        recommended: List[str] = []

        # CSV lookup requires CSV documents to exist AND tabular catalog query requirements
        if "csv" in corpus_file_types and any(
            w in combined_text for w in ["csv", "table", "catalog", "catalogue", "parts", "inventory", "stock qty"]
        ):
            recommended.append("csv_lookup")

        # Calculator requires explicit arithmetic calculation responsibilities
        if any(
            w in combined_text
            for w in [
                "calculate", "computation", "compute", "math", "arithmetic",
                "calculate total", "calculate cost", "bulk discount", "total cost",
            ]
        ):
            recommended.append("calculator")

        # Current Date requires temporal validation or explicit date lookups
        if any(
            w in combined_text
            for w in [
                "current date", "today's date", "order date", "current datetime",
                "deadline", "check date", "current time", "dates",
            ]
        ):
            recommended.append("current_datetime")

        # Weather requires meteorological forecasting
        if any(
            w in combined_text
            for w in ["weather", "forecast", "voyage", "sea condition", "port weather", "wind", "storm"]
        ):
            recommended.append("public_weather_api")

        return recommended
