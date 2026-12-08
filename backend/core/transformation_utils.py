"""
Safe expression evaluator and dtype helpers for the transformation engine.
Uses AST walking — eval() is never called.
"""
from __future__ import annotations
import ast
import operator as op

import numpy as np

# Same limit as the exported script (script_template.py), so both give the same result.
MAX_RESULT_CHARS = 1_000_000
# A saved formula is at most 500 characters (MappingUpdateRequest), so nothing longer is real.
MAX_EXPRESSION_CHARS = 500


def checked_mul(a, b):
    """a * b, but refuses text repeated to more than MAX_RESULT_CHARS before building it."""
    for text, count in ((a, b), (b, a)):
        if isinstance(text, str) and isinstance(count, int) and len(text) * max(count, 0) > MAX_RESULT_CHARS:
            raise ValueError(f"Result longer than {MAX_RESULT_CHARS} characters")
    return a * b


class SafeEvaluator:
    _BINOPS = {
        ast.Add:  op.add,
        ast.Sub:  op.sub,
        ast.Mult: checked_mul,
        ast.Div:  op.truediv,
    }
    _UNARYOPS = {ast.USub: op.neg}
    _ALLOWED_NAMES = {"x"}

    def eval_expression(self, expr: str, context: dict):
        if len(expr) > MAX_EXPRESSION_CHARS:
            raise ValueError(f"Expression is longer than {MAX_EXPRESSION_CHARS} characters")
        tree = ast.parse(expr, mode="eval")
        result = self._eval_node(tree.body, context)
        if isinstance(result, str) and len(result) > MAX_RESULT_CHARS:
            raise ValueError(f"Result longer than {MAX_RESULT_CHARS} characters")
        return result

    def _eval_node(self, node, context):
        if isinstance(node, ast.BinOp):
            op_fn = self._BINOPS.get(type(node.op))
            if not op_fn:
                raise ValueError("Only + - * / can be used for sums in a formula.")
            return op_fn(
                self._eval_node(node.left, context),
                self._eval_node(node.right, context),
            )
        if isinstance(node, ast.UnaryOp):
            op_fn = self._UNARYOPS.get(type(node.op))
            if not op_fn:
                raise ValueError("Only a minus sign can go in front of x or a number.")
            return op_fn(self._eval_node(node.operand, context))
        if isinstance(node, ast.Name):
            if node.id not in self._ALLOWED_NAMES:
                raise ValueError(f"Only x can stand for the value in a formula, not {node.id}.")
            return context[node.id]
        if isinstance(node, ast.Constant):
            # type() and not isinstance(): True and False are ints to Python, and bytes
            # can be repeated like text without passing through the text length check.
            if type(node.value) not in (int, float, str):
                raise ValueError("Only numbers and text are allowed in an expression.")
            return node.value
        raise ValueError("Only x, numbers, text in quotes and + - * / are allowed in a formula.")


def dtype_cast(x, dtype: str):
    try:
        if dtype == "float":   return float(x)
        if dtype == "integer": return int(x)
        if dtype == "string":  return str(x)
        if dtype == "boolean": return bool(x)
        return x
    except (ValueError, TypeError, OverflowError):
        return np.nan


def _is_nan(x) -> bool:
    return isinstance(x, float) and np.isnan(x)


def direct_convert(x, expression: str, source_dtype: str, target_dtype: str):
    """Apply a Direct formula to one non-empty value. A value that cannot be
    read as the source type, or a result that cannot be written as the target
    type, raises ValueError so the caller counts it as an error."""
    x = dtype_cast(x, source_dtype)
    if _is_nan(x):
        raise ValueError(f"Value cannot be read as {source_dtype}")
    x = SafeEvaluator().eval_expression(expression, {"x": x})
    result = dtype_cast(x, target_dtype)
    if _is_nan(result):
        raise ValueError(f"Result cannot be written as {target_dtype}")
    return round_float_noise(result)


def round_float_noise(x):
    """A float result rounded to 15 significant digits. Computers store 78.6 * 2.2046
    as 173.28155999999998; this gives 173.28156 and keeps every digit a float holds
    reliably. Whole numbers are left alone: they carry no rounding noise, and a long
    ID such as 1234567890123456 would lose its last digit. The exported script does
    the same, so both give equal output."""
    if isinstance(x, float) and np.isfinite(x) and not x.is_integer():
        return float(f"{x:.15g}")
    return x


def categorical_convert(x, mapping_str: str):
    if len(mapping_str) > 10_000:
        return np.nan
    mapping = ast.literal_eval(mapping_str)
    if not isinstance(mapping, dict):
        raise ValueError("Categorical instructions must be a Python dict literal")
    mapping = {str(k): v for k, v in mapping.items()}
    return mapping.get(str(x), np.nan)


def validate_expression(expression: str) -> tuple[bool, str]:
    """Validate a Direct expression without applying it. Returns (valid, message)."""
    try:
        SafeEvaluator().eval_expression(expression, {"x": 1.0})
        return True, "Expression is valid (allowed: +, -, *, /; variable: x)."
    except ValueError as e:
        return False, str(e)
    except SyntaxError as e:
        return False, f"Syntax error: {e}"
    except Exception as e:
        return False, f"Invalid expression: {e}"
