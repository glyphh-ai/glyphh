"""The graph ops over the architecture spec (docs/specs/stage-standards.md, sections 4.2, 6.2 and 12): synchronous
cycles and depth, reachability, long untraced paths, the viewer's mapping, trust boundaries and their crossings, one
writer per entity, the patterns against the blocks, and the plan's order."""

from typing import Any

from glyphh.stage.arith import by_id
from glyphh.stage.generic import Result, bad, ok, said
from glyphh.stage.paths import Env, empty, items


def _sync(env: Env, path: str = "interfaces[]") -> dict[str, list[str]]:
    """Each component's synchronous callees among the components."""
    components = by_id(env, "components")
    edges: dict[str, list[str]] = {c: [] for c in components}
    for _, f in items(path, env):
        if f.get("style") == "sync" and f.get("from") in components and f.get("to") in components:
            edges[str(f["from"])].append(str(f["to"]))
    return edges


def _cycle(edges: dict[str, list[str]]) -> list[str]:
    state: dict[str, int] = {}

    def visit(node: str, trail: list[str]) -> list[str]:
        state[node] = 1
        for nxt in edges.get(node, []):
            if state.get(nxt) == 1:
                return [*trail[trail.index(nxt):], nxt] if nxt in trail else [node, nxt]
            if nxt not in state and (found := visit(nxt, [*trail, nxt])):
                return found
        state[node] = 2
        return []

    for start in edges:
        if start not in state and (found := visit(start, [start])):
            return found
    return []


def sync_cycle(a: dict[str, Any], env: Env) -> Result:
    found = _cycle(_sync(env, a.get("interfaces", "interfaces[]")))
    return bad(f"A synchronous cycle: {' → '.join(found)}.", found) if found else ok("No synchronous cycle.")


def _deepest(edges: dict[str, list[str]]) -> list[str]:
    memo: dict[str, list[str]] = {}

    def longest(node: str, seen: frozenset[str]) -> list[str]:
        if node in memo:
            return memo[node]
        best = [node]
        for nxt in edges.get(node, []):
            if nxt not in seen:
                tail = longest(nxt, seen | {nxt})
                best = [node, *tail] if len(tail) + 1 > len(best) else best
        memo[node] = best
        return best

    return max((longest(n, frozenset({n})) for n in edges), key=len, default=[])


def sync_depth(a: dict[str, Any], env: Env) -> Result:
    path = _deepest(_sync(env, a.get("interfaces", "interfaces[]")))
    hops, most = max(len(path) - 1, 0), a.get("at_most", 4)
    if hops > most:
        return bad(f"{hops} synchronous hops, over {most}: {' → '.join(path)}.", path)
    return ok(f"The deepest path has {hops} synchronous hops.")


def reachable(a: dict[str, Any], env: Env) -> Result:
    called = {str(f.get("to")) for _, f in items(a.get("interfaces", "interfaces[]"), env)}
    lost = [str(c.get("id")) for _, c in items(a.get("components", "components[]"), env)
            if empty(c.get("actors")) and str(c.get("id")) not in called]
    return bad(f"Neither an entry point nor called: {said(lost)}.", lost) if lost else ok("Every component is reached.")


def untraced_paths(a: dict[str, Any], env: Env) -> Result:
    traces = env.architecture().get("observability", {}).get("traces") or {}
    path = _deepest(_sync(env, a.get("interfaces", "interfaces[]")))
    if max(len(path) - 1, 0) <= a.get("at_most", 2):
        return ok("No request path is longer than the untraced limit.")
    if empty(traces.get("tool")) or empty(traces.get("propagation")):
        return bad(f"A path of {len(path) - 1} hops ({' → '.join(path)}) with no tracing named.", path)
    return ok(f"Tracing ({traces['tool']}) covers the long paths.")


def _items(viewer: Any, outside: str) -> list[str]:
    layers = viewer.get("layers") if isinstance(viewer, dict) else None
    return [str(i.get("id")) for layer in layers or [] if layer.get("id") != outside
            for zone in layer.get("zones") or [] for i in zone.get("items") or []]


def viewer_map(a: dict[str, Any], env: Env) -> Result:
    viewer = env.bundle.get("_viewer") or {}
    every = {str(i.get("id")) for layer in viewer.get("layers") or [] for z in layer.get("zones") or []
             for i in z.get("items") or []}
    mapped = [str(c.get("item")) for c in by_id(env, "components").values()]
    problems = [f"{i} is not on the viewer" for i in mapped if i not in every]
    problems += [f"{i} is mapped twice" for i in sorted({i for i in mapped if mapped.count(i) > 1})]
    problems += [f"{i} has no component" for i in _items(viewer, a.get("outside_layer", "outside")) if i not in mapped]
    return bad(f"{said(problems)}.", problems) if problems else ok("The spec and the viewer agree.")


def crossings(env: Env) -> tuple[dict[str, str], list[str], list[dict[str, Any]]]:
    """Each component's boundary, the problems, and the interfaces whose ends are in different boundaries."""
    spec, where = env.architecture(), {}
    problems = []
    for b in spec.get("boundaries") or []:
        for c in b.get("components") or []:
            problems += [f"{c} is in two boundaries"] if c in where else []
            where[str(c)] = str(b.get("id"))
    problems += [f"{c} is in no boundary" for c in by_id(env, "components") if c not in where]
    cross = [f for f in spec.get("interfaces") or [] if where.get(str(f.get("from")), "outside") !=
             where.get(str(f.get("to")), "outside")]
    return where, problems, cross


def boundaries(a: dict[str, Any], env: Env) -> Result:
    _, problems, cross = crossings(env)
    problems += [f"{f.get('id')} crosses a boundary with no {need}" for f in cross for need in a.get("require", [])
                 if empty(f.get(need))]
    return bad(f"{said(problems)}.", problems) if problems else ok(f"{len(cross)} interfaces cross a boundary.")


def single_owner(a: dict[str, Any], env: Env) -> Result:
    spec = env.architecture()
    if env.pattern is not None:
        owners = {str(s.get("owner")) for s in env.pattern.get("schemas") or []}
        wrong = [str(f.get("id")) for f in spec.get("interfaces") or [] if f.get("writes")
                 and f.get("to") in env.scope and str(f.get("from")) not in owners]
        return bad(f"Written by a component that owns no schema: {said(wrong)}.") if wrong else ok("Owners write.")
    owner = {str(d.get("id")): str(d.get("owner")) for d in spec.get("data") or []}
    wrong = [f"{f.get('id')} writes {e}" for f in spec.get("interfaces") or [] if f.get("writes")
             for e in f.get("entities") or [] if owner.get(str(e)) != str(f.get("to"))]
    return bad(f"Writes past the owner: {said(wrong)}.", wrong) if wrong else ok("Only each entity's owner writes it.")


def patterns_blocks(a: dict[str, Any], env: Env) -> Result:
    wired = {str(b.get("id") or b.get("name")) for b in env.bundle.get("_blocks") or [] if isinstance(b, dict)}
    named = [(str(p.get("as")), str(b)) for p in env.architecture().get("patterns") or []
             for b in p.get("blocks") or []]
    missing = [f"{p}: block {b}" for p, b in named if b not in wired]
    if missing:
        return bad(f"Declared blocks not in the project's wiring: {said(missing)}.", missing)
    return ok("Every declared pattern's blocks are wired." if named else "No pattern names a block.")


def plan_order(a: dict[str, Any], env: Env) -> Result:
    plan = env.root if env.kind == "plan" else env.bundle.get("_plan")
    steps = [s for p in (plan or {}).get("phases") or [] for s in p.get("steps") or []]
    at = {str(s.get("id")): n for n, s in enumerate(steps)}
    problems = []
    for n, step in enumerate(steps):
        for before in step.get("after") or []:
            if str(before) not in at:
                problems.append(f"{step.get('id')} waits on {before}, which is no step")
            elif at[str(before)] >= n:
                problems.append(f"{step.get('id')} waits on {before}, which comes later")
    return bad(f"{said(problems)}.", problems) if problems else ok(f"{len(steps)} steps in a valid order.")
