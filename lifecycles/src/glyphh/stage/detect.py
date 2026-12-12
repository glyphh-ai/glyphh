"""Patterns found in the code (docs/specs/stage-standards.md, section 4.3): every published pattern's signatures,
each deterministic, run over the repository. A dependency in a manifest or lockfile, a path glob, a regular
expression in files of named types, or a resource in infrastructure files. Answers `[{pattern, signature, file}]`."""

import json
import re
import tomllib
from collections.abc import Callable
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from glyphh.stage.generic import Result, bad, ok, said
from glyphh.stage.paths import Env
from glyphh.stage.repo import walk

Found = dict[str, str]
LARGEST = 1_000_000
MANIFESTS = {"pyproject.toml": "pypi", "uv.lock": "pypi", "package.json": "npm", "package-lock.json": "npm",
             "go.mod": "go", "Cargo.toml": "cargo"}


def _pypi(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def _requirement(text: str) -> str:
    return _pypi(re.split(r"[\s<>=!~;\[(@]", text.strip(), maxsplit=1)[0])


def _pyproject(text: str) -> set[str]:
    doc = tomllib.loads(text)
    project, poetry = doc.get("project", {}), doc.get("tool", {}).get("poetry", {})
    found = [*project.get("dependencies", []), *[d for g in project.get("optional-dependencies", {}).values()
                                                 for d in g]]
    found += [d for g in doc.get("dependency-groups", {}).values() for d in g if isinstance(d, str)]
    return {_requirement(d) for d in found} | {_pypi(n) for n in poetry.get("dependencies", {})}


def _uv_lock(text: str) -> set[str]:
    return {_pypi(p["name"]) for p in tomllib.loads(text).get("package", []) if "name" in p}


def _package_json(text: str) -> set[str]:
    doc = json.loads(text)
    keys = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
    return {n for k in keys for n in doc.get(k, {}) or {}}


def _package_lock(text: str) -> set[str]:
    doc = json.loads(text)
    found = {k.rpartition("node_modules/")[2] for k in doc.get("packages", {}) if "node_modules/" in k}
    return found | set(doc.get("dependencies", {}) or {})


def _go_mod(text: str) -> set[str]:
    return {m.group(1) for m in re.finditer(r"^\s*(?:require\s+)?([\w.\-]+\.[\w.\-]+/[^\s]+)\s+v", text, re.M)}


def _cargo(text: str) -> set[str]:
    doc = tomllib.loads(text)
    return {n for k, v in doc.items() if k.endswith("dependencies") and isinstance(v, dict) for n in v}


READERS: dict[str, Callable[[str], set[str]]] = {"pyproject.toml": _pyproject, "uv.lock": _uv_lock,
                                                 "package.json": _package_json, "package-lock.json": _package_lock,
                                                 "go.mod": _go_mod, "Cargo.toml": _cargo}


def _globbed(rel: str, pattern: str) -> bool:
    return fnmatch(rel, pattern) or (pattern.startswith("**/") and _globbed(rel, pattern[3:]))


def _text(path: Path) -> str:
    return path.read_text(errors="ignore") if path.stat().st_size <= LARGEST else ""


class Repo:
    """The repository read once: its files, each manifest's packages, its infrastructure files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.files = [p.relative_to(root).as_posix() for p in walk(root)]
        self.packages: list[tuple[str, str, str]] = []  # ecosystem, name, file
        for rel in self.files:
            name = rel.rpartition("/")[2]
            if name in READERS:
                try:
                    held = READERS[name](_text(root / rel))
                except (ValueError, tomllib.TOMLDecodeError, AttributeError, TypeError):
                    continue
                self.packages += [(MANIFESTS[name], n, rel) for n in sorted(held)]

    def dependency(self, s: dict[str, Any]) -> str | None:
        want = _pypi(s["name"]) if s.get("ecosystem") == "pypi" else s["name"]
        return next((f for e, n, f in self.packages if e == s.get("ecosystem") and (
            n == want or (e == "go" and n.startswith(want)))), None)

    def file(self, s: dict[str, Any]) -> str | None:
        return next((f for f in self.files if _globbed(f, s["glob"])), None)

    def content(self, s: dict[str, Any]) -> str | None:
        pattern = re.compile(s["regex"])
        return next((f for f in self.files if any(_globbed(f, g) for g in s.get("files", ["**/*"]))
                     and pattern.search(_text(self.root / f))), None)

    def infra(self, s: dict[str, Any]) -> str | None:
        for rel in self.files:
            name, text = rel.rpartition("/")[2], None
            if s.get("image") and re.fullmatch(r"(docker-)?compose[\w.-]*\.ya?ml", name):
                text = _text(self.root / rel)
                if any(fnmatch(i, s["image"]) for i in re.findall(r"image:\s*[\"']?([^\s\"']+)", text)):
                    return rel
            if s.get("terraform") and name.endswith(".tf") and _terraform(_text(self.root / rel), s):
                return rel
            if s.get("fly") and name == "fly.toml" and s["fly"].lower() in _text(self.root / rel).lower():
                return rel
        return None


def _terraform(text: str, s: dict[str, Any]) -> bool:
    for block in re.split(r"(?m)^(?=resource\s)", text):
        if not re.match(rf'resource\s+"{re.escape(s["terraform"])}"', block):
            continue
        if not s.get("attribute"):
            return True
        value = re.search(rf'^\s*{re.escape(s["attribute"])}\s*=\s*"([^"]*)"', block, re.M)
        if value and fnmatch(value.group(1), str(s.get("value", "*"))):
            return True
    return False


def signature(s: dict[str, Any]) -> str:
    """A signature in one line, as a dismissal names it."""
    if s["kind"] == "dependency":
        return f"dependency:{s.get('ecosystem')}:{s['name']}"
    if s["kind"] == "file":
        return f"file:{s['glob']}"
    if s["kind"] == "content":
        return f"content:{s['regex']}"
    held = [f"{k}={s[k]}" for k in ("image", "terraform", "attribute", "value", "fly") if s.get(k)]
    return "infra:" + ",".join(held)


def scan(root: Path, patterns: list[dict[str, Any]]) -> list[Found]:
    """Every pattern whose signatures match the repository, once per matching signature, with the file it is in."""
    repo, found = Repo(root), []
    for p in patterns:
        name = str(p.get("id") or p.get("name"))
        name = name if name.startswith("glyphh/") else f"glyphh/pattern/{name.rpartition('/')[2]}"
        for s in p.get("detect") or []:
            try:
                hit = getattr(repo, s["kind"])(s)
            except (KeyError, AttributeError, re.error):
                continue
            if hit:
                found.append({"pattern": name, "signature": signature(s), "file": hit})
    return found


def _bare(name: Any) -> str:
    return str(name).partition("@")[0]


def _dismissed(f: Found, dismiss: list[dict[str, Any]]) -> bool:
    return any(_bare(d.get("pattern")) == f["pattern"] and d.get("file") == f["file"] and d.get("reason")
               and d.get("signature") in (None, "", f["signature"]) for d in dismiss)


def detect(a: dict[str, Any], env: Env) -> Result:
    spec = env.architecture()
    found = scan(env.repo, env.patterns)
    declared = {_bare(p.get("pattern")) for p in spec.get("patterns") or [] if isinstance(p, dict)}
    env.bundle.setdefault("_detected", []).extend(f for f in found if f not in env.bundle["_detected"])
    if a.get("direction") == "declared":
        seen = {f["pattern"] for f in found}
        missing = sorted(declared - seen)
        if missing:
            return bad(f"Declared and not found in the code: {said(missing)}.", ["patterns"])
        return ok(f"Every declared pattern ({len(declared)}) is found in the code.")
    loose = [f for f in found if f["pattern"] not in declared and not _dismissed(f, spec.get("dismiss") or [])]
    if loose:
        shown = [f"{f['pattern']} ({f['signature']} in {f['file']})" for f in loose]
        return bad(f"Found in the code and not declared or dismissed: {said(shown)}.", [f["file"] for f in loose])
    return ok(f"{len(found)} signatures matched, every one declared or dismissed.")
