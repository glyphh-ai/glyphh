"""A judge's citations, checked (docs/specs/stage-standards.md, section 5.3): every `at` is an artifact section
(`decisions.ADR-002`, `architecture.spec.json#quality.Q-latency-read`, `architecture.md#Decisions`) or a
`path:line` in the repository, and every `quote` appears there word for word, whitespace aside. A judge with one
citation that does not check fails, whatever it concluded."""

import json
import re
from pathlib import Path
from typing import Any

from glyphh.stage.paths import Env

LINE = re.compile(r"^(?P<path>[^#:\s][^:]*):(?P<line>\d+)(?:-(?P<end>\d+))?$")
AROUND = 20


def norm(text: str) -> str:
    return " ".join(text.split())


def _texts(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False) + " " + " ".join(_strings(value))


def _strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return [str(value)] if value is not None else []


def _part(held: Any, part: str) -> Any:
    index = re.fullmatch(r"(.*)\[(\d+)\]", part)
    if index:
        held = _part(held, index.group(1)) if index.group(1) else held
        return held[int(index.group(2))] if isinstance(held, list) and int(index.group(2)) < len(held) else None
    if isinstance(held, dict):
        return held.get(part)
    if isinstance(held, list):
        return next((i for i in held if isinstance(i, dict) and part in (i.get("id"), i.get("name"))), None)
    return None


def section(held: Any, dotted: str) -> Any:
    """An artifact's section by a dotted path, a list's item by its id, name or `[n]`."""
    for part in [p for p in re.split(r"\.(?![^\[]*\])", dotted) if p]:
        held = _part(held, part)
        if held is None:
            return None
    return held


def _prose(text: str, heading: str) -> str | None:
    lines, start = text.splitlines(), None
    for n, line in enumerate(lines):
        if line.startswith("#") and norm(line.lstrip("#")).lower() == norm(heading).lower():
            start = n
        elif start is not None and line.startswith("#"):
            return "\n".join(lines[start:n])
    return "\n".join(lines[start:]) if start is not None else None


class Sources:
    """What a citation may point at: the bundle's artifacts by file name, the root, the prose, the repository."""

    def __init__(self, env: Env, files: dict[str, Any]) -> None:
        self.env, self.files = env, files

    def at(self, at: str) -> str | None:
        found = LINE.match(at)
        if found and (self.env.repo / found.group("path")).is_file():
            return self._lines(self.env.repo / found.group("path"), int(found.group("line")), found.group("end"))
        name, hash_, rest = at.partition("#")
        if hash_ and name in self.files:
            held = self.files[name]
            return _prose(held, rest) if isinstance(held, str) else self._json(section(held, rest))
        return self._json(section(self.env.root, at))

    def _lines(self, path: Path, line: int, end: str | None) -> str | None:
        lines = path.read_text(errors="ignore").splitlines()
        if not 1 <= line <= len(lines):
            return None
        last = int(end) if end else line + AROUND
        return "\n".join(lines[line - 1:last])

    @staticmethod
    def _json(value: Any) -> str | None:
        return None if value is None else _texts(value)


def problems(output: dict[str, Any], sources: Sources) -> list[str]:
    """Every citation of a judge's output that does not check; none when each does."""
    cited = output.get("citations")
    if not isinstance(cited, list) or not cited:
        return ["it cites nothing"]
    found = []
    for c in cited:
        at, quote = str((c or {}).get("at", "")), str((c or {}).get("quote", ""))
        text = sources.at(at) if at else None
        if text is None:
            found.append(f"{at or '(no at)'} is no section of the artifacts nor a line of the repository")
        elif not norm(quote) or norm(quote) not in norm(text):
            found.append(f"the quote {quote[:60]!r} is not at {at}")
    return found
