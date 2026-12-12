"""The ops over the repository at the commit (docs/specs/stage-standards.md, sections 7 and 12): coverage from the
report the suite wrote (Cobertura `coverage.xml`, coverage.py's `coverage.json`, `lcov.info`), tests named in a JUnit
report, a build step's change against the files and components the step names, and the design tokens' contrast
(WCAG 2.2)."""

import json
import re
import subprocess
import xml.etree.ElementTree as ET  # noqa: N817 (the usual name)
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from glyphh.stage.arith import num
from glyphh.stage.generic import Result, bad, ok, said
from glyphh.stage.paths import Env, dig, flat

SKIP = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".mypy_cache", ".pytest_cache"}
Lines = dict[str, dict[int, bool]]  # file → line → covered
Branches = list[tuple[int, int]]  # (covered, total) per file


def walk(repo: Path) -> Iterator[Path]:
    """Every file in the repository, the usual build, cache and dependency folders left out."""
    for path in sorted(repo.rglob("*")):
        if path.is_file() and not SKIP & set(path.relative_to(repo).parts[:-1]):
            yield path


def git(repo: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return ""


def base(repo: Path) -> str:
    """Where the branch left the default branch (`origin/HEAD`, else `origin/main` or `origin/master`)."""
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        if found := git(repo, "merge-base", "HEAD", ref).strip():
            return found
    return ""


def changed(repo: Path) -> list[str]:
    """The files the branch changes against the default branch, and any not committed."""
    since = base(repo)
    found = git(repo, "diff", "--name-only", f"{since}...HEAD").split() if since else []
    status = git(repo, "status", "--porcelain", "--untracked-files=all")
    found += [line[3:].split(" -> ")[-1] for line in status.splitlines() if len(line) > 3]
    return sorted(set(found))


def _cobertura(path: Path) -> tuple[Lines, Branches]:
    lines: Lines = {}
    branches: Branches = []
    for cls in ET.parse(path).getroot().iter("class"):
        held = lines.setdefault(cls.get("filename", ""), {})
        for line in cls.iter("line"):
            held[int(line.get("number", 0))] = int(line.get("hits", 0)) > 0
            cond = re.match(r"\d+% \((\d+)/(\d+)\)", line.get("condition-coverage", ""))
            branches += [(int(cond.group(1)), int(cond.group(2)))] if cond else []
    return lines, branches


def _coveragepy(path: Path) -> tuple[Lines, Branches]:
    lines: Lines = {}
    branches: Branches = []
    for name, held in json.loads(path.read_text()).get("files", {}).items():
        lines[name] = {n: True for n in held.get("executed_lines", [])} | {n: False for n in held.get("missing_lines",
                                                                                                    [])}
        summary = held.get("summary", {})
        branches.append((summary.get("covered_branches", 0), summary.get("num_branches", 0)))
    return lines, branches


def _lcov(path: Path) -> tuple[Lines, Branches]:
    lines: Lines = {}
    branches: Branches = []
    current: dict[int, bool] = {}
    for raw in path.read_text().splitlines():
        key, _, value = raw.partition(":")
        if key == "SF":
            current = lines.setdefault(value, {})
        elif key == "DA":
            n, hits = value.split(",")[:2]
            current[int(n)] = int(hits) > 0
        elif key == "BRDA":
            taken = value.split(",")[-1]
            branches.append((int(taken not in ("-", "0")), 1))
    return lines, branches


REPORTS = {"coverage.xml": _cobertura, "coverage.json": _coveragepy, "lcov.info": _lcov}


def _report(repo: Path) -> tuple[str, Lines, Branches] | None:
    for path in walk(repo):
        if path.name in REPORTS:
            return (str(path.relative_to(repo)), *REPORTS[path.name](path))
    return None


def _mine(lines: Lines, files: list[str]) -> Lines:
    held = {f: v for f, v in lines.items() if any(f.endswith(c) or c.endswith(f) for c in files)}
    return held or lines


def _added(repo: Path) -> dict[str, set[int]]:
    since = base(repo)
    found: dict[str, set[int]] = {}
    current = ""
    for line in git(repo, "diff", "-U0", f"{since}...HEAD").splitlines() if since else []:
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("@@") and current and (hunk := re.search(r"\+(\d+)(?:,(\d+))?", line)):
            start, size = int(hunk.group(1)), int(hunk.group(2) or 1)
            found.setdefault(current, set()).update(range(start, start + size))
    return found


def _percent(lines: Lines) -> float:
    held = [c for f in lines.values() for c in f.values()]
    return 100 * sum(held) / len(held) if held else 100.0


def coverage(a: dict[str, Any], env: Env) -> Result:
    found = _report(env.repo)
    if found is None:
        return bad("No coverage report (coverage.xml, coverage.json or lcov.info) in the repository.")
    name, lines, branches = found
    problems, shown = [], []
    if a.get("line") is not None:
        got = _percent(_mine(lines, changed(env.repo)))
        shown.append(f"lines {got:.1f}%")
        problems += [f"line coverage {got:.1f}% under {num(a['line']):g}%"] if got < (num(a["line"]) or 0) else []
    if a.get("branch") is not None:
        covered, total = sum(b[0] for b in branches), sum(b[1] for b in branches)
        got = 100 * covered / total if total else 100.0
        shown.append(f"branches {got:.1f}%")
        problems += [f"branch coverage {got:.1f}% under {num(a['branch']):g}%"] if got < (num(a["branch"]) or 0) else []
    if a.get("new_code") is not None:
        added = _added(env.repo)
        new = {f: {n: c for n, c in held.items() if n in added.get(next((k for k in added if f.endswith(k) or
               k.endswith(f)), ""), set())} for f, held in lines.items()}
        got = _percent(new)
        shown.append(f"new lines {got:.1f}%")
        problems += [f"new-code coverage {got:.1f}% under {num(a['new_code']):g}%"] if got < (
            num(a["new_code"]) or 0) else []
    return bad(f"{name}: {'; '.join(problems)}.", [name]) if problems else ok(f"{name}: {', '.join(shown)}.")


def _passing(repo: Path) -> tuple[list[str], list[str]]:
    """The JUnit reports in the repository, and the names of the tests they record as passing."""
    reports, names = [], []
    for path in walk(repo):
        if path.suffix != ".xml" or b"<testsuite" not in path.read_bytes()[:4096]:
            continue
        reports.append(str(path.relative_to(repo)))
        for case in ET.parse(path).getroot().iter("testcase"):
            if not any(case.find(t) is not None for t in ("failure", "error", "skipped")):
                names.append(f"{case.get('classname', '')} {case.get('name', '')}")
    return reports, names


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower())


def tests_named(a: dict[str, Any], env: Env) -> Result:
    ids = [str(i) for i in (a["ids"] if isinstance(a["ids"], list) else flat(a["ids"], env))]
    reports, names = _passing(env.repo)
    if not reports:
        return bad("No JUnit test report in the repository.")
    held = [_norm(n) for n in names]
    missing = [i for i in ids if not any(_norm(i).strip("_") in n for n in held)]
    if missing:
        return bad(f"No passing test named for {said(missing)} in {said(reports)}.", missing)
    return ok(f"{len(ids)} named tests pass in {said(reports)}.")


def _step(env: Env) -> dict[str, Any] | None:
    plan = env.bundle.get("_plan") or {}
    steps = [s for p in plan.get("phases") or [] for s in p.get("steps") or []]
    wanted = env.bundle.get("_step") or git(env.repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    return next((s for s in steps if s.get("id") == wanted), None) or next(
        (s for s in steps if str(s.get("id")) and str(s.get("id")) in str(wanted)), None)


def _inside(path: str, step: dict[str, Any], env: Env) -> bool:
    if any(fnmatch(path, f) or path.startswith(f.rstrip("/") + "/") for f in step.get("files") or []):
        return True
    where = {str(c.get("id")): c for c in (env.bundle.get("_components") or {}).get("components") or []}
    for c in step.get("components") or []:
        roots = [str(r) for r in (where.get(str(c), {}).get("paths") or [where.get(str(c), {}).get("path") or c])]
        if any(path.startswith(r.rstrip("/") + "/") or f"/{c}/" in f"/{path}" for r in roots):
            return True
    return path.startswith(".glyphh/")


def diff_scope(a: dict[str, Any], env: Env) -> Result:
    step = _step(env)
    if step is None:
        return bad("No plan step matches this branch, so its change cannot be checked against it.")
    outside = [p for p in changed(env.repo) if not _inside(p, step, env)]
    most = int(num(a.get("max_outside")) or 0)
    if len(outside) > most:
        return bad(f"{len(outside)} changed files outside step {step.get('id')} (at most {most}): {said(outside)}.",
                   outside)
    return ok(f"The change stays within step {step.get('id')}.")


def _luminance(colour: str) -> float | None:
    held = colour.strip().lstrip("#")
    held = "".join(c * 2 for c in held) if len(held) == 3 else held
    if not re.fullmatch(r"[0-9a-fA-F]{6}", held):
        return None
    channels = [int(held[n:n + 2], 16) / 255 for n in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(fore: str, back: str) -> float | None:
    """WCAG 2.2's contrast ratio of two hex colours."""
    one, two = _luminance(fore), _luminance(back)
    if one is None or two is None:
        return None
    return (max(one, two) + 0.05) / (min(one, two) + 0.05)


def _token(env: Env, path: str) -> Any:
    root = env.root if env.kind == "ux" else env.bundle.get("_ux")
    held = dig(root, f"tokens.{path}") if isinstance(root, dict) else None
    held = held if held is not None else dig(root, path)
    return held.get("value") if isinstance(held, dict) else held


def contrast(a: dict[str, Any], env: Env) -> Result:
    least, problems, shown = num(a.get("at_least")) or 4.5, [], []
    for fore, back in a.get("pairs") or []:
        got = ratio(str(_token(env, fore)), str(_token(env, back)))
        if got is None:
            problems.append(f"{fore} on {back}: not both hex colours")
        elif got < least:
            problems.append(f"{fore} on {back}: {got:.2f}:1, under {least:g}:1")
        else:
            shown.append(f"{got:.2f}")
    return bad(f"{said(problems)}.", problems) if problems else ok(f"{len(shown)} pairs at or above {least:g}:1.")
