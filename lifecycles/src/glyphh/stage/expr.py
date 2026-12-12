"""The expressions a layered standard writes (docs/specs/stage-standards.md in glyphh-ai/server, section 12): a
rule's or a check's `applies_when`, an assert's `where` and `test`. Python's expression syntax, held to a small
whitelist: names (fields of the root, or of the item inside `any`, `all`, `count`, `sum`, the outer names still
seen), attribute access, literals, `and`/`or`/`not`, comparisons, `+ - * /`, and the functions below. A missing field
is None. This is the server's evaluator (`glyphh_server/standards/expr.py`) rule for rule, so both read a standard
the same way; nothing in an expression can run code.
"""

import ast
from collections.abc import Callable
from typing import Any

FUNCTIONS: tuple[str, ...] = ("any", "all", "count", "sum", "len", "exists", "scoped", "startswith")
_BOOL = (ast.And, ast.Or)
_CMP = (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn)
_ARITH = (ast.Add, ast.Sub, ast.Mult, ast.Div)
_LEAVES = (ast.Expression, ast.Load, ast.Constant, ast.Name, ast.Attribute, ast.List, ast.Tuple)
_NODES = (ast.BoolOp, ast.UnaryOp, ast.Not, ast.USub, ast.Compare, ast.BinOp, ast.Call, *_BOOL, *_CMP, *_ARITH)
Scope = dict[str, Any]


def problems(text: Any, at: str) -> list[str]:
    """Every reason this is not an expression of the language; none when it is."""
    if not isinstance(text, str) or not text.strip():
        return [f"{at}: must be an expression"]
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as err:
        return [f"{at}: does not parse: {err.msg}"]
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, _LEAVES + _NODES):
            found.append(f"{at}: {type(node).__name__} is not allowed in an expression")
        elif isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS):
            found.append(f"{at}: only {', '.join(FUNCTIONS)} may be called")
        elif isinstance(node, ast.Call) and node.keywords:
            found.append(f"{at}: a call takes no named arguments")
    return found


def _field(held: Any, name: str) -> Any:
    return held.get(name) if isinstance(held, dict) else None


def _listed(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _within(scope: Scope, item: Any) -> Scope:
    return {**scope, **item} if isinstance(item, dict) else scope


def _calls(scope: Scope) -> dict[str, Callable[..., Any]]:
    def judged(node: ast.expr, item: Any) -> Any:
        return _eval(node, _within(scope, item))

    return {
        "any": lambda xs, c: any(judged(c, i) for i in _listed(xs)),
        "all": lambda xs, c: all(judged(c, i) for i in _listed(xs)),
        "count": lambda xs, c=None: sum(1 for i in _listed(xs) if c is None or judged(c, i)),
        "sum": lambda xs, c: sum(_number(judged(c, i)) for i in _listed(xs)),
    }


def _number(value: Any) -> float:
    return value if isinstance(value, int | float) and not isinstance(value, bool) else 0


def _plain(name: str, args: list[Any], scope: Scope) -> Any:
    if name == "len":
        return len(args[0]) if isinstance(args[0], list | str | dict) else 0
    if name == "exists":
        return args[0] not in (None, "", [], {})
    if name == "startswith":
        return isinstance(args[0], str) and args[0].startswith(str(args[1]))
    held = set(_listed(scope.get("_scope")))
    return [i for i in _listed(args[0]) if _field(i, "id") in held or _field(i, "component") in held]


def _call(node: ast.Call, scope: Scope) -> Any:
    name = node.func.id
    folds = _calls(scope)
    if name in folds:
        return folds[name](_eval(node.args[0], scope), *node.args[1:])
    return _plain(name, [_eval(a, scope) for a in node.args], scope)


def _compare(node: ast.Compare, scope: Scope) -> bool:
    left = _eval(node.left, scope)
    for op, right_node in zip(node.ops, node.comparators, strict=True):
        right = _eval(right_node, scope)
        if not _holds(op, left, right):
            return False
        left = right
    return True


def _holds(op: ast.cmpop, left: Any, right: Any) -> bool:
    if isinstance(op, ast.Eq | ast.NotEq):
        return (left == right) == isinstance(op, ast.Eq)
    if isinstance(op, ast.In | ast.NotIn):
        inside = isinstance(right, list | str | dict) and left in right
        return inside == isinstance(op, ast.In)
    if not all(isinstance(v, int | float) and not isinstance(v, bool) for v in (left, right)):
        return False
    pairs = {ast.Lt: left < right, ast.LtE: left <= right, ast.Gt: left > right, ast.GtE: left >= right}
    return pairs[type(op)]


def _arith(node: ast.BinOp, scope: Scope) -> float:
    left, right = _number(_eval(node.left, scope)), _number(_eval(node.right, scope))
    if isinstance(node.op, ast.Div):
        return left / right if right else 0
    return {ast.Add: left + right, ast.Sub: left - right, ast.Mult: left * right}[type(node.op)]


def _eval(node: ast.expr, scope: Scope) -> Any:  # noqa: PLR0911 (one branch per node kind)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return {"true": True, "false": False, "null": None}.get(node.id, scope.get(node.id))
    if isinstance(node, ast.Attribute):
        return _field(_eval(node.value, scope), node.attr)
    if isinstance(node, ast.List | ast.Tuple):
        return [_eval(e, scope) for e in node.elts]
    if isinstance(node, ast.BoolOp):
        values = (bool(_eval(v, scope)) for v in node.values)
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.UnaryOp):
        value = _eval(node.operand, scope)
        return not value if isinstance(node.op, ast.Not) else -_number(value)
    if isinstance(node, ast.Compare):
        return _compare(node, scope)
    if isinstance(node, ast.BinOp):
        return _arith(node, scope)
    return _call(node, scope)


def evaluate(text: str, scope: Scope) -> Any:
    """The expression's value over `scope`; a ValueError naming every problem for one outside the language."""
    found = problems(text, "expression")
    if found:
        raise ValueError("; ".join(found))
    return _eval(ast.parse(text, mode="eval").body, scope)


def holds(text: str | None, scope: Scope) -> bool:
    """A condition over the artifact: true when none is written."""
    return True if text is None else bool(evaluate(text, scope))
