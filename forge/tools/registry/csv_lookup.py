"""Safe CSV tabular search tool with path traversal and ReDoS protection."""

import csv
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
from pydantic import Field

from forge.core.security.path_guard import resolve_safe_path
from forge.core.security.redos_guard import is_safe_regex
from forge.core.errors import SecurityViolationError
from forge.tools.base import BaseTool, ToolParameterSchema, ToolResult


class CSVLookupInput(ToolParameterSchema):
    """Input parameters for CSV lookup searches."""

    csv_path: str = Field(..., description="Path to CSV file within workspace")
    query: str = Field(..., description="Search keyword or pattern to match")
    column: Optional[str] = Field(default=None, description="Optional column name to filter on")
    max_results: int = Field(default=5, ge=1, le=50, description="Maximum matching rows to return")


class CSVLookupTool(BaseTool):
    """Safely searches tabular CSV data with path traversal and ReDoS protection."""

    name: str = "csv_lookup"
    description: str = "Search catalog or tabular data in an approved CSV file by keyword or column value."
    input_schema = CSVLookupInput

    def __init__(self, allowed_root: Optional[Path] = None):
        super().__init__()
        self.allowed_root = Path(allowed_root).resolve() if allowed_root else Path.cwd().resolve()

    async def _execute_impl(self, arguments: Dict[str, Any]) -> ToolResult:
        csv_rel = arguments.get("csv_path", "")
        query = arguments.get("query", "").strip()
        column = arguments.get("column")
        max_results = min(int(arguments.get("max_results", 5)), 50)

        # 1. Path traversal security check
        try:
            safe_csv_path = resolve_safe_path(target_path=csv_rel, allowed_root=self.allowed_root)
        except SecurityViolationError as sec_err:
            return ToolResult(success=False, error=f"Security violation: {sec_err}")
        except Exception as exc:
            return ToolResult(success=False, error=f"Path resolution error: {exc}")

        if not safe_csv_path.exists() or not safe_csv_path.is_file():
            return ToolResult(success=False, error=f"CSV file does not exist: {safe_csv_path.name}")

        if safe_csv_path.suffix.lower() != ".csv":
            return ToolResult(success=False, error="Target file must have a .csv extension")

        # 2. ReDoS safety check
        if not is_safe_regex(query):
            return ToolResult(
                success=False,
                error="Query contains an unsafe regex pattern susceptible to ReDoS",
            )

        # 3. Read and filter CSV
        try:
            pattern = re.compile(re.escape(query), re.IGNORECASE)
        except Exception as re_err:
            return ToolResult(success=False, error=f"Malformed search pattern: {re_err}")

        matching_rows: List[Dict[str, Any]] = []
        try:
            with open(safe_csv_path, mode="r", encoding="utf-8-sig", errors="replace") as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames:
                    return ToolResult(success=False, error="CSV file has no header columns")

                if column and column not in reader.fieldnames:
                    return ToolResult(
                        success=False,
                        error=f"Column '{column}' not found. Available columns: {reader.fieldnames}",
                    )

                for row_idx, row in enumerate(reader, start=1):
                    # Check matching criteria
                    if column:
                        val = row.get(column, "")
                        is_match = bool(pattern.search(str(val)))
                    else:
                        is_match = any(pattern.search(str(v)) for v in row.values() if v)

                    if is_match:
                        cleaned = {k: v.strip() for k, v in row.items() if k}
                        cleaned["_row_number"] = row_idx
                        matching_rows.append(cleaned)
                        if len(matching_rows) >= max_results:
                            break

            return ToolResult(
                success=True,
                result={
                    "total_matches": len(matching_rows),
                    "rows": matching_rows,
                    "source_file": safe_csv_path.name,
                },
            )
        except Exception as read_err:
            return ToolResult(success=False, error=f"Failed to read CSV: {read_err}")
