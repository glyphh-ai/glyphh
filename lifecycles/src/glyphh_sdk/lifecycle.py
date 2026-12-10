"""A lifecycle read and checked whole: its schema, then the graph's own rules (spec section 4).

The baseline (section 9) is the server's to check at publish; this is what the SDK can know from the file alone.
"""

import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from glyphh_sdk import resources
from glyphh_sdk.errors import ContractRefused


@dataclass(frozen=True)
class Lifecycle:
    doc: dict[str, Any]

    @property
    def name(self) -> str:
        return f"{self.doc['id']}@{self.doc['version']}"

    @property
    def git(self) -> dict[str, Any]:
        return self.doc["git"]

    def stage(self, stage_id: str) -> dict[str, Any]:
        for stage in self.doc["stages"]:
            if stage["id"] == stage_id:
                return stage
        raise KeyError(stage_id)

    def stages_allowing(self, program: str) -> list[str]:
        return [s["id"] for s in self.doc["stages"] if program in s.get("programs", [])]


def load(path: Path) -> Lifecycle:
    doc = json.loads(path.read_text(encoding="utf-8"))
    found = problems(doc)
    if found:
        raise ContractRefused(f"{path} is not a valid lifecycle:\n  " + "\n  ".join(found), reason="lifecycle")
    return Lifecycle(doc)


def problems(doc: Any) -> list[str]:
    """Every problem, schema first; the graph is checked only once the schema holds."""
    found = resources.problems("lifecycle", doc)
    return found or graph_problems(doc)


def graph_problems(doc: dict[str, Any]) -> list[str]:
    ids = [s["id"] for s in doc["stages"]]
    kinds = {s["id"]: s["kind"] for s in doc["stages"]}
    found = [f"stage {i!r} is named twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    starts = [i for i in ids if kinds[i] == "start"]
    if starts != [doc["start"]]:
        found.append(f"exactly one stage of kind start, {doc['start']!r}, is wanted; found {starts}")
    for edge in doc["edges"]:
        ends = (edge["from"], edge["to"])
        found += [f"edge {edge['from']}→{edge['to']}: no stage {e!r}" for e in ends if e not in kinds]
    if found:
        return found
    forward = _forward(doc["edges"])
    reach = _reachable(doc["start"], forward)
    found += [f"stage {i!r} cannot be reached from {doc['start']!r}" for i in ids if i not in reach]
    found += [f"stage {i!r} has no path to a release" for i in ids if not _ends_in_release(i, forward, kinds)]
    found += _backward_problems(doc)
    return found


def _forward(edges: list[dict[str, Any]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for edge in edges:
        if edge.get("on", "pass") == "pass":
            out.setdefault(edge["from"], []).append(edge["to"])
    return out


def _reachable(start: str, forward: dict[str, list[str]]) -> set[str]:
    seen, todo = {start}, deque([start])
    while todo:
        for nxt in forward.get(todo.popleft(), []):
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def _ends_in_release(stage: str, forward: dict[str, list[str]], kinds: dict[str, str]) -> bool:
    return any(kinds[s] == "release" for s in _reachable(stage, forward))


def _backward_problems(doc: dict[str, Any]) -> list[str]:
    """A fail or return edge points backwards: its target comes before its source on the pass edges."""
    forward = _forward(doc["edges"])
    found = []
    for edge in doc["edges"]:
        if edge.get("on", "pass") != "pass" and edge["from"] not in _reachable(edge["to"], forward):
            found.append(f"edge {edge['from']}→{edge['to']} on {edge['on']} does not point backwards")
    return found
