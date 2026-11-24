"""Sandboxed AST-based arithmetic calculator tool with zero arbitrary code execution."""

import ast
import math
from typing import Any, Dict
from pydantic import Field

from forge.core.errors import ValidationError
from forge.tools.base import BaseTool, ToolParameterSchema, ToolResult


class CalculatorInput(ToolParameterSchema):
    """Input parameters for mathematical calculations."""

    expression: str = Field(
        ...,
        description="Mathematical expression to evaluate (e.g. '1450 * 4 + 580')",
        max_length=200,
    )


class CalculatorTool(BaseTool):
    """Safely evaluates arithmetic expressions using Python AST without eval() or exec()."""

    name: str = "calculator"
    description: str = "Perform safe numerical arithmetic (addition, subtraction, multiplication, division, powers, rounding)."
    input_schema = CalculatorInput

    ALLOWED_FUNCTIONS = {
        "round": round,
        "abs": abs,
        "min": min,
        "max": max,
        "sqrt": math.sqrt,
        "floor": math.floor,
        "ceil": math.ceil,
    }

    MAX_AST_NODES = 50

    async def _execute_impl(self, arguments: Dict[str, Any]) -> ToolResult:
        expr = arguments.get("expression", "").strip()
        if not expr:
            return ToolResult(success=False, error="Expression cannot be empty")

        if len(expr) > 200:
            return ToolResult(success=False, error="Expression exceeds maximum length of 200 characters")

        try:
            parsed = ast.parse(expr, mode="eval")
        except SyntaxError as e:
            return ToolResult(success=False, error=f"Invalid mathematical syntax: {e}")

        # Protect against complexity bomb (too many AST nodes)
        node_count = sum(1 for _ in ast.walk(parsed))
        if node_count > self.MAX_AST_NODES:
            return ToolResult(
                success=False,
                error=f"Expression complexity exceeded ({node_count} nodes > max {self.MAX_AST_NODES})",
            )

        try:
            result = self._eval_node(parsed.body)
            # Format clean output
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            return ToolResult(success=True, result=result)
        except ZeroDivisionError:
            return ToolResult(success=False, error="Division by zero is undefined")
        except OverflowError:
            return ToolResult(success=False, error="Numerical calculation overflow")
        except ValidationError as val_err:
            return ToolResult(success=False, error=str(val_err))
        except Exception as unk_err:
            return ToolResult(success=False, error=f"Calculation error: {unk_err}")

    def _eval_node(self, node: ast.AST) -> Any:
        """Recursively evaluates strictly whitelisted AST nodes."""
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValidationError(f"Constants of type '{type(node.value).__name__}' are not permitted")

        if isinstance(node, ast.UnaryOp):
            operand = self._eval_node(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +operand
            elif isinstance(node.op, ast.USub):
                return -operand
            raise ValidationError(f"Unary operator '{type(node.op).__name__}' is not permitted")

        if isinstance(node, ast.BinOp):
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)

            if isinstance(node.op, ast.Add):
                return left + right
            elif isinstance(node.op, ast.Sub):
                return left - right
            elif isinstance(node.op, ast.Mult):
                return left * right
            elif isinstance(node.op, ast.Div):
                if right == 0:
                    raise ZeroDivisionError()
                return left / right
            elif isinstance(node.op, ast.FloorDiv):
                if right == 0:
                    raise ZeroDivisionError()
                return left // right
            elif isinstance(node.op, ast.Mod):
                if right == 0:
                    raise ZeroDivisionError()
                return left % right
            elif isinstance(node.op, ast.Pow):
                if abs(right) > 100:
                    raise ValidationError("Exponent exceeds safety limit of 100")
                return left ** right
            raise ValidationError(f"Binary operator '{type(node.op).__name__}' is not permitted")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise ValidationError("Only direct mathematical function calls are permitted")
            func_name = node.func.id
            if func_name not in self.ALLOWED_FUNCTIONS:
                raise ValidationError(f"Function '{func_name}' is not in the approved math whitelist")

            args = [self._eval_node(arg) for arg in node.args]
            return self.ALLOWED_FUNCTIONS[func_name](*args)

        raise ValidationError(
            f"AST element '{type(node).__name__}' is strictly forbidden in calculator"
        )
