"""A safe arithmetic evaluator.

``eval`` on user (or speech-recognised!) input would be a remote-code-execution
hole. Instead the expression is parsed into an AST and only a whitelist of
numeric node types is interpreted, with guards against huge exponents.
"""

from __future__ import annotations

import ast
import math
import operator
import re

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {
    "sqrt": math.sqrt,
    "sin": lambda x: math.sin(math.radians(x)),
    "cos": lambda x: math.cos(math.radians(x)),
    "tan": lambda x: math.tan(math.radians(x)),
    "log": math.log10,
    "ln": math.log,
    "abs": abs,
    "round": round,
}
_CONSTS = {"pi": math.pi, "e": math.e}

_WORDS = [
    (r"\bplus\b", "+"),
    (r"\bminus\b", "-"),
    (r"\b(?:times|multiplied by|x)\b", "*"),
    (r"\bdivided by\b", "/"),
    (r"\bover\b", "/"),
    (r"\bto the power of\b", "**"),
    (r"\bsquared\b", "**2"),
    (r"\bcubed\b", "**3"),
    (r"\bsquare root of\b", "sqrt"),
    (r"\bmod(?:ulo)?\b", "%"),
    (r"(\d+(?:\.\d+)?)\s*percent of\b", r"\1/100*"),
    (r"\^", "**"),
]

MAX_EXPONENT = 10_000


class CalcError(ValueError):
    pass


def words_to_expression(text: str) -> str:
    expr = text.lower()
    for pattern, repl in _WORDS:
        expr = re.sub(pattern, repl, expr)
    # "sqrt 16" -> "sqrt(16)"
    expr = re.sub(r"\b(" + "|".join(_FUNCS) + r")\s+(\d+(?:\.\d+)?)", r"\1(\2)", expr)
    return expr.strip()


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise CalcError("exponent too large")
        try:
            return _BINOPS[type(node.op)](left, right)
        except ZeroDivisionError as exc:
            raise CalcError("division by zero") from exc
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCS
        and not node.keywords
    ):
        return _FUNCS[node.func.id](*(_eval(a) for a in node.args))
    raise CalcError(f"unsupported expression: {ast.dump(node)[:40]}")


def calculate(text: str) -> float:
    expr = words_to_expression(text)
    if len(expr) > 200:
        raise CalcError("expression too long")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise CalcError(f"could not parse {expr!r}") from exc
    return _eval(tree)


def format_number(x: float) -> str:
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e15:
        return str(int(x))
    if isinstance(x, float):
        return f"{x:.6g}"
    return str(x)
