"""The table ops over the architecture spec (docs/specs/stage-standards.md, sections 6.2 and 12): STRIDE over each
trust-boundary crossing, failure modes over every part, and an ADR for every choice that needs one."""

from typing import Any

from glyphh.stage.arith import by_id, num
from glyphh.stage.generic import Result, bad, ok, said
from glyphh.stage.graph import crossings
from glyphh.stage.paths import Env, empty, items

FMEA_FIELDS = ("detection", "effect", "mitigation", "recovery")


def stride(a: dict[str, Any], env: Env) -> Result:
    spec = env.architecture()
    _, _, cross = crossings(env)
    cross += [f for f in spec.get("interfaces") or [] if f.get("external_facing") and f not in cross]
    controls = {str(c.get("id")) for _, c in items(a.get("controls", "controls[]"), env)}
    risks = {str(r.get("id")) for _, r in items(a.get("risks", "risks[]"), env)}
    rows = [t for _, t in items(a.get("threats", "threats[]"), env)]
    problems = []
    for f in cross:
        for category in a.get("categories") or []:
            row = next((t for t in rows if t.get("interface") == f.get("id") and t.get("category") == category), None)
            if row is None:
                problems.append(f"{f.get('id')}: no {category} threat")
            elif str(row.get("mitigation")) not in controls and str(row.get("accepted_risk")) not in risks:
                problems.append(f"{f.get('id')}: the {category} threat names no control or accepted risk")
    if problems:
        return bad(f"{len(problems)} gaps in the STRIDE table: {said(problems)}.", ["threats"])
    return ok(f"{len(cross)} crossings, each examined for {len(a.get('categories') or [])} categories.")


def _incomplete(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r.get('id')} has no {f}" for r in rows for f in FMEA_FIELDS if empty(r.get(f))]


def fmea(a: dict[str, Any], env: Env) -> Result:
    rows = [r for r in env.architecture().get("failures") or [] if isinstance(r, dict)]
    if "modes" in a:
        mine = [r for r in rows if r.get("component") in env.scope]
        problems = [f"no {m} failure for {said(env.scope)}" for m in a["modes"] if not any(r.get("mode") == m
                                                                                       for r in mine)]
        problems += _incomplete([r for r in mine if r.get("mode") in a["modes"]])
        return bad(f"{said(problems)}.", ["failures"]) if problems else ok(f"Every one of {len(a['modes'])} modes.")
    parts = [str(c.get("id")) for _, c in items(a.get("components", "components[]"), env)]
    parts += [str(e.get("id")) for _, e in items(a.get("external", "context.external[]"), env)]
    problems = [f"{p} has no failure mode" for p in parts if not any(r.get("component") == p for r in rows)]
    for store in [c for c in by_id(env, "components").values() if c.get("kind") == "store"]:
        problems += [f"{store['id']} has no {m} mode" for m in a.get("store_modes", []) if not any(
            r.get("component") == store["id"] and m in str(r.get("mode", "")) for r in rows)]
    problems += _incomplete(rows)
    return bad(f"{said(problems)}.", ["failures"]) if problems else ok(f"{len(rows)} failure modes over {len(parts)}.")


def _needs(env: Env, threshold: float) -> list[tuple[str, Any]]:
    """Every choice that needs an ADR, with the ADR id it names (None when it names none)."""
    spec, found = env.architecture(), []
    for c in by_id(env, "components").values():
        if c.get("kind") == "store" or c.get("build") == "built":
            found.append((f"component {c['id']}", c.get("adr")))
    found += [(f"pattern {p.get('as')}", p.get("adr")) for p in spec.get("patterns") or [] if isinstance(p, dict)]
    for r in spec.get("risks") or []:
        score = (num(r.get("likelihood")) or 0) * (num(r.get("impact")) or 0)
        if score >= threshold and not empty(r.get("acceptance")):
            found.append((f"accepted risk {r.get('id')}", r.get("adr") or _affecting(spec, str(r.get("id")))))
    return found


def _affecting(spec: dict[str, Any], target: str) -> str | None:
    return next((str(d.get("id")) for d in spec.get("decisions") or [] if target in (d.get("affects") or [])), None)


def adr_coverage(a: dict[str, Any], env: Env) -> Result:
    decisions = {str(d.get("id")) for _, d in items(a.get("decisions", "decisions[]"), env)}
    needs = _needs(env, num(a.get("risk_threshold")) or 12)
    missing = [f"{what} names no ADR" if empty(adr) else f"{what} names {adr}, which is no ADR"
               for what, adr in needs if str(adr) not in decisions]
    return bad(f"{said(missing)}.", ["decisions"]) if missing else ok(f"{len(needs)} choices, each with its ADR.")
