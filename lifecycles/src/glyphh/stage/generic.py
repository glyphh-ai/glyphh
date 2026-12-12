"""The generic assert ops (docs/specs/stage-standards.md, section 12): presence, shape, counts, sets, terms,
sentences, references, uniqueness, traces, expressions, the prose's headings and files named in an artifact. Each
answers `(outcome, detail, at)`: `pass` or `fail`, what was found in plain words, and where."""

import re
from typing import Any

from jsonschema import Draft202012Validator

from glyphh.stage import expr
from glyphh.stage.paths import Env, dig, empty, flat, found, items, opened, values

Result = tuple[str, str, list[str]]
ID_TOKEN = re.compile(r"\b[A-Z]{1,5}-[A-Za-z0-9][A-Za-z0-9-]*\b")


def ok(detail: str) -> Result:
    return "pass", detail, []


def bad(detail: str, at: list[str] | None = None) -> Result:
    return "fail", detail, at or []


def said(found: list[str], most: int = 8) -> str:
    more = f" and {len(found) - most} more" if len(found) > most else ""
    return ", ".join(found[:most]) + more


def seen(names: dict[str, Any], holder: Any) -> dict[str, Any]:
    return {**names, **holder} if isinstance(holder, dict) else names


def chosen(path: str, where: str | None, env: Env) -> list[tuple[str, Any]]:
    """The items at a path the `where` condition keeps; a `where` sees the item, or the object a scalar is in."""
    names = env.names()
    return [(at, i) for at, i, held in opened(path, env) if expr.holds(where, seen(names, held))]


def kept(path: str, where: str | None, env: Env) -> list[Any]:
    """Every scalar at a path the `where` keeps."""
    return [i for _, i in chosen(path, where, env)]


def schema(a: dict[str, Any], env: Env) -> Result:
    wanted = env.artifact.get("schema")
    if not isinstance(wanted, dict):
        return bad("The stage standard gives no schema for its artifact.")
    if env.root is None:
        return bad(f"{env.artifact.get('root', 'The artifact')} is not written yet.")
    errors = sorted(Draft202012Validator(wanted).iter_errors(env.root), key=lambda e: list(map(str, e.path)))
    found = [f"{'.'.join(map(str, e.path)) or '(top)'}: {e.message}" for e in errors]
    return bad(f"{len(found)} schema errors: {said(found)}", found[:20]) if found else ok("It validates.")


def fields(a: dict[str, Any], env: Env) -> Result:
    missing = []
    for at, item in chosen(a["path"], a.get("where"), env):
        missing += [f"{at}.{f}" for f in a["fields"] if empty(dig(item, f))]
    if missing:
        return bad(f"Missing or empty: {said(missing)}.", missing)
    return ok(f"Every item at {a['path']} has {', '.join(a['fields'])}.")


def _groups(a: dict[str, Any], env: Env) -> list[tuple[str, list[Any]]]:
    """What a count counts: each list a path reaches through `[]` on its own (every ADR's alternatives), else every
    item at the path as one group."""
    held = found(a["path"], env)
    lists = [(at, v) for at, v, _ in held if isinstance(v, list)]
    if len(held) > 1 and len(lists) == len(held) and "[]" in a["path"] and not a["path"].endswith("[]"):
        names = env.names()
        return [(at, [i for i in v if expr.holds(a.get("where"), seen(names, i))]) for at, v in lists]
    return [(a["path"], [i for _, i in chosen(a["path"], a.get("where"), env)])]


def count(a: dict[str, Any], env: Env) -> Result:
    least, most, problems, shown = a.get("at_least"), a.get("at_most"), [], []
    for at, group in _groups(a, env):
        n = len({repr(v) for v in group}) if a.get("distinct") else len(group)
        shown.append(f"{n} at {at}")
        if least is not None and n < least:
            problems.append(f"{n} at {at}, fewer than {least}")
        if most is not None and n > most:
            problems.append(f"{n} at {at}, more than {most}")
    return bad(f"{said(problems)}.", [a["path"]]) if problems else ok(f"{said(shown)}.")


def covers(a: dict[str, Any], env: Env) -> Result:
    have = {str(v) for v in kept(a["path"], a.get("where"), env)}
    missing = sorted(str(v) for v in a["values"] if str(v) not in have)
    return bad(f"{a['path']} lacks {said(missing)}.", [a["path"]]) if missing else ok(f"{a['path']} covers them all.")


def within(a: dict[str, Any], env: Env) -> Result:
    allowed = {str(v) for v in a["values"]}
    outside = sorted({str(v) for v in kept(a["path"], a.get("where"), env)} - allowed)
    return bad(f"Not allowed at {a['path']}: {said(outside)}.", [a["path"]]) if outside else ok("All allowed.")


def _texts(at: str, value: Any) -> list[tuple[str, str]]:
    if isinstance(value, str):
        return [(at, value)]
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in _texts(f"{at}.{k}", v)]
    if isinstance(value, list):
        return [t for n, v in enumerate(value) for t in _texts(f"{at}[{n}]", v)]
    return []


def no_terms(a: dict[str, Any], env: Env) -> Result:
    terms = [str(t) for t in a["terms"]]
    pattern = re.compile(r"\b(" + "|".join(re.escape(t) for t in terms) + r")\b", re.IGNORECASE) if terms else None
    found = []
    for path in a["paths"]:
        for at, value in values(path, env):
            found += [f"{m.group(1)!r} at {w}" for w, text in _texts(at, value) for m in pattern.finditer(text)] if (
                pattern) else []
    return bad(f"Vague words: {said(found)}.", found) if found else ok("No vague word.")


def sentences(a: dict[str, Any], env: Env) -> Result:
    long = []
    for at, value in items(a["path"], env):
        n = len([s for s in re.split(r"(?<=[.!?])\s+", str(value).strip()) if s])
        if isinstance(value, str) and n > a["at_most"]:
            long.append(f"{at} ({n})")
    return bad(f"More than {a['at_most']} sentences: {said(long)}.", long) if long else ok("Short enough.")


def refs(a: dict[str, Any], env: Env) -> Result:
    targets = a["to"] if isinstance(a["to"], list) else [a["to"]]
    known = {str(v) for t in targets for v in flat(t, env)}
    unknown = sorted({str(v) for v in kept(a["path"], a.get("where"), env)} - known)
    return bad(f"Not found: {said(unknown)}.", [a["path"]]) if unknown else ok("Every reference resolves.")


def unique(a: dict[str, Any], env: Env) -> Result:
    seen = [str(v) for v in flat(a["path"], env)]
    twice = sorted({v for v in seen if seen.count(v) > 1})
    return bad(f"Used more than once: {said(twice)}.", [a["path"]]) if twice else ok("Each is used once.")


def traced(a: dict[str, Any], env: Env) -> Result:
    places = [*(a["by"] if isinstance(a["by"], list) else [a["by"]]), *a.get("or_in", [])]
    have = {str(v) for p in places for v in flat(p, env)}
    left = [str(v) for v in kept(a["ids"], a.get("where"), env) if str(v) not in have]
    return bad(f"Not traced: {said(left)}.", [a["ids"]]) if left else ok("Every one is traced.")


def test(a: dict[str, Any], env: Env) -> Result:
    if "path" not in a:
        return ok("It holds.") if expr.holds(a["test"], env.names()) else bad(f"Does not hold: {a['test']}")
    names = env.names()
    failing = [at for at, i, held in opened(a["path"], env) if expr.holds(a.get("where"), seen(names, held))
               and not expr.holds(a["test"], seen(names, held))]
    return bad(f"Does not hold at {said(failing)}: {a['test']}", failing) if failing else ok("It holds for each.")


def _norm(text: str) -> str:
    return re.sub(r"[\s_-]+", " ", text.strip("# ").lower()).strip()


def _ids(value: Any) -> set[str]:
    if isinstance(value, dict):
        own = {str(value["id"])} if isinstance(value.get("id"), str) else set()
        return own | {i for v in value.values() for i in _ids(v)}
    if isinstance(value, list):
        return {i for v in value for i in _ids(v)}
    return set()


def headings(a: dict[str, Any], env: Env) -> Result:
    found = [_norm(line) for line in env.prose.splitlines() if line.startswith("#")]
    at, missing = 0, []
    for section in env.artifact.get("sections", []):
        hit = next((n for n in range(at, len(found)) if found[n].startswith(_norm(section))), None)
        missing += [section] if hit is None else []
        at = at if hit is None else hit + 1
    known = _ids(env.root) | _ids(env.bundle)
    unknown = sorted({t for t in ID_TOKEN.findall(env.prose) if t not in known})
    problems = ([f"no heading, in order, for {said(missing)}"] if missing else []) + (
        [f"unknown ids {said(unknown)}"] if unknown else [])
    return bad("The prose has " + "; ".join(problems) + ".", missing + unknown) if problems else ok("It matches.")


def files_exist(a: dict[str, Any], env: Env) -> Result:
    missing = [str(p) for p in flat(a["path"], env) if not (env.repo / str(p)).exists()]
    return bad(f"Not in the repository: {said(missing)}.", missing) if missing else ok("Every file named exists.")
