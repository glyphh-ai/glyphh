"""Where a check reads (docs/specs/stage-standards.md, section 12): the artifact bundle a stage program loads, dotted
paths into it with `[]` for each item of a list, and `"{param}"` read from a rule's effective params.

The root is the stage's own structured artifact (`architecture.spec.json`, `requirements.json`, …); the bundle's
other artifacts are `_architecture`, `_requirements`, `_prd`, `_plan`, `_components`, `_blueprint`, `_ux`,
`_viewer`; a pattern rule's check also sees `_pattern` (its declaration) and `_scope` (its component ids).
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PARAM = re.compile(r"\{([a-z][a-z0-9_]*)\}")


@dataclass
class Env:
    """What one check runs over."""

    kind: str
    root: Any
    bundle: dict[str, Any] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    repo: Path = field(default_factory=Path.cwd)
    artifact: dict[str, Any] = field(default_factory=dict)
    prose: str = ""
    pattern: dict[str, Any] | None = None
    scope: list[str] = field(default_factory=list)
    patterns: list[dict[str, Any]] = field(default_factory=list)
    base: str | None = None

    def names(self) -> dict[str, Any]:
        """The names an expression sees: the rule's params, beneath the root's fields, the other artifacts and the
        pattern's declaration."""
        own = dict(self.root) if isinstance(self.root, dict) else {}
        return self.params | own | self.bundle | {"_pattern": self.pattern or {}, "_scope": self.scope}

    def architecture(self) -> dict[str, Any]:
        """The architecture spec: the root at the architecture stage, the bundle's elsewhere."""
        held = self.root if self.kind == "architecture" else self.bundle.get("_architecture")
        return held if isinstance(held, dict) else {}


def sub(value: Any, params: dict[str, Any]) -> Any:
    """`"{name}"` is the param's value; inside a longer text each `{name}` of a known param is its JSON."""
    if not isinstance(value, str):
        return value
    whole = PARAM.fullmatch(value)
    if whole and whole.group(1) in params:
        return params[whole.group(1)]
    return PARAM.sub(lambda m: json.dumps(params[m.group(1)]) if m.group(1) in params else m.group(0), value)


def args(given: Any, params: dict[str, Any]) -> Any:
    """An assert's arguments with every `{param}` read, nested `and` entries too."""
    if isinstance(given, dict):
        return {k: args(v, params) for k, v in given.items()}
    if isinstance(given, list):
        return [args(v, params) for v in given]
    return sub(given, params)


Found = tuple[str, Any, Any]  # where, the value, and the object it was read from (what a `where` sees)


def _start(first: str, env: Env) -> Found:
    name = first.removesuffix("[]")
    if name.startswith("_"):
        return name, env.names().get(name), env.names()
    root = env.root if isinstance(env.root, dict) else {}
    return name, root.get(name), root


def _step(held: list[Found], part: str) -> list[Found]:
    name, each = part.removesuffix("[]"), part.endswith("[]")
    out: list[Found] = []
    for at, value, _ in held:
        got = value.get(name) if isinstance(value, dict) else None
        out += _spread(f"{at}.{name}", got) if each else [(f"{at}.{name}", got, value)]
    return out


def _spread(at: str, value: Any) -> list[Found]:
    return [(f"{at}[{n}]", v, v) for n, v in enumerate(value)] if isinstance(value, list) else []


def found(path: str, env: Env) -> list[Found]:
    """Every value at a path, each with where it is (`interfaces[2].timeout_ms`) and the object holding it."""
    parts = path.split(".")
    at, value, holder = _start(parts[0], env)
    held = _spread(at, value) if parts[0].endswith("[]") else [(at, value, holder)]
    for part in parts[1:]:
        held = _step(held, part)
    return held


def values(path: str, env: Env) -> list[tuple[str, Any]]:
    return [(at, value) for at, value, _ in found(path, env)]


def opened(path: str, env: Env) -> list[Found]:
    """The items at a path: a list's elements (each seen as itself), or the value itself."""
    out: list[Found] = []
    for at, value, holder in found(path, env):
        out += _spread(at, value) if isinstance(value, list) else [(at, value, holder)] if value is not None else []
    return out


def items(path: str, env: Env) -> list[tuple[str, Any]]:
    return [(at, value) for at, value, _ in opened(path, env)]


def flat(path: str, env: Env) -> list[Any]:
    """Every scalar at a path, lists opened."""
    return [value for _, value, _ in opened(path, env)]


def dig(held: Any, dotted: str) -> Any:
    """A field of an object by a dotted name (`schema.format`)."""
    for part in dotted.split("."):
        held = held.get(part) if isinstance(held, dict) else None
    return held


def empty(value: Any) -> bool:
    return value in (None, "", [], {})
