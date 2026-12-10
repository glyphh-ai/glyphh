"""What the package ships: the JSON Schemas and Glyphh's defaults (the stock lifecycle and the default programs).

The server reads the same files from the installed package (`glyphh_sdk.resources.defaults_root()`,
`glyphh_sdk.resources.schema("lifecycle")`), so the SDK and the server check against one copy.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from glyphh_sdk.errors import ContractRefused

PACKAGE = Path(__file__).parent
SCHEMAS = ("lifecycle", "program", "project", "lock", "release")


def defaults_root() -> Path:
    """The folder copied into a home repository's `.glyphh/glyphh/`."""
    return PACKAGE / "defaults"


def schema_path(name: str) -> Path:
    if name not in SCHEMAS:
        raise KeyError(name)
    return PACKAGE / "schemas" / f"{name}.schema.json"


@cache
def schema(name: str) -> dict[str, Any]:
    return json.loads(schema_path(name).read_text(encoding="utf-8"))


def problems(name: str, doc: Any) -> list[str]:
    """Every way `doc` breaks the named schema, one line each, sorted by where."""
    validator = Draft202012Validator(schema(name))
    found = sorted(validator.iter_errors(doc), key=lambda e: list(map(str, e.absolute_path)))
    return [f"{'/'.join(map(str, e.absolute_path)) or '(top)'}: {e.message}" for e in found]


def check(name: str, doc: Any) -> None:
    """Refuse a document that breaks its schema, every problem listed."""
    found = problems(name, doc)
    if found:
        raise ContractRefused(f"{name} is not valid:\n  " + "\n  ".join(found), reason="schema")
