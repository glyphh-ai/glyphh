"""A program's contract, `program.json`: its schema, its inputs and outputs, and the files it may write."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from glyphh_sdk import resources
from glyphh_sdk.errors import ContractRefused

PYTHON_TYPES: dict[str, type | tuple[type, ...]] = {"string": str, "integer": int, "boolean": bool, "array": list}


@dataclass(frozen=True)
class Contract:
    doc: dict[str, Any]

    @property
    def id(self) -> str:
        return self.doc["id"]

    @property
    def actions(self) -> list[str]:
        return self.doc["git"]["actions"]

    @property
    def writes(self) -> list[str]:
        return self.doc["git"]["files"]["write"]

    def may_write(self, path: str) -> bool:
        return any(glob_regex(g).match(path) for g in self.writes)


def load(folder: Path) -> Contract:
    doc = json.loads((folder / "program.json").read_text(encoding="utf-8"))
    resources.check("program", doc)
    return Contract(doc)


def glob_regex(glob: str) -> re.Pattern[str]:
    """A git-style glob over forward-slash paths: `**` any depth, `*` and `?` within one part."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        else:
            out.append({"*": "[^/]*", "?": "[^/]"}.get(glob[i], re.escape(glob[i])))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def _field_problems(name: str, spec: dict[str, Any], value: Any) -> list[str]:
    kind = spec["type"]
    wrong = not isinstance(value, PYTHON_TYPES[kind]) or (kind == "integer" and isinstance(value, bool))
    if wrong:
        article = "an" if kind[0] in "aeiou" else "a"
        return [f"{name}: {article} {kind} is wanted, not {type(value).__name__}"]
    if kind == "array":
        item = PYTHON_TYPES[spec["items"]]
        if not all(isinstance(v, item) for v in value):
            return [f"{name}: every item must be a {spec['items']}"]
    found = []
    size = len(value) if isinstance(value, str | list) else value if kind == "integer" else None
    if "max" in spec and size is not None and size > spec["max"]:
        found.append(f"{name}: at most {spec['max']}, not {size}")
    if "pattern" in spec and isinstance(value, str) and not re.fullmatch(spec["pattern"], value):
        found.append(f"{name}: must match {spec['pattern']}")
    return found


def check_fields(what: str, fields: dict[str, Any], given: dict[str, Any]) -> dict[str, Any]:
    """Check values against an `inputs` or `outputs` map; refuse with every problem listed."""
    found = [f"{n}: not in the contract" for n in sorted(set(given) - set(fields))]
    for name, spec in fields.items():
        if given.get(name) is None:
            if spec.get("required", True):
                found.append(f"{name}: required")
            continue
        found += _field_problems(name, spec, given[name])
    if found:
        raise ContractRefused(f"the {what} break the program's contract:\n  " + "\n  ".join(found), reason="contract")
    return {k: v for k, v in given.items() if v is not None}
