"""Every assert op a `script` check may name (docs/specs/stage-standards.md, section 12), and how one is run: its
`{param}` values read from the rule's effective params, then the op, then each of its `and` ops, every one of which
must pass too. An op the kit does not know fails, naming it; so does one missing an argument it needs."""

from collections.abc import Callable
from typing import Any

from glyphh.stage import arith, generic, graph, patternops, repo, tables
from glyphh.stage.detect import detect
from glyphh.stage.generic import Result, bad
from glyphh.stage.paths import Env, args

Op = Callable[[dict[str, Any], Env], Result]

OPS: dict[str, Op] = {
    "schema": generic.schema, "fields": generic.fields, "count": generic.count, "covers": generic.covers,
    "within": generic.within, "no_terms": generic.no_terms, "sentences": generic.sentences, "refs": generic.refs,
    "unique": generic.unique, "traced": generic.traced, "expr": generic.test, "headings": generic.headings,
    "files_exist": generic.files_exist, "detect": detect, "coverage": repo.coverage, "tests_named": repo.tests_named,
    "latency_budget": arith.latency_budget, "availability_composite": arith.availability_composite,
    "timeouts_fit": arith.timeouts_fit, "recovery_rpo_rto": arith.recovery_rpo_rto, "sync_cycle": graph.sync_cycle,
    "sync_depth": graph.sync_depth, "reachable": graph.reachable, "viewer_map": graph.viewer_map,
    "boundaries": graph.boundaries, "stride": tables.stride, "fmea": tables.fmea, "adr_coverage": tables.adr_coverage,
    "cost_sum": arith.cost_sum, "risk_threshold": arith.risk_threshold, "single_owner": graph.single_owner,
    "untraced_paths": graph.untraced_paths, "spof": arith.spof, "connection_budget": patternops.connection_budget,
    "statement_timeouts": patternops.statement_timeouts, "rebuild_rto": patternops.rebuild_rto,
    "patterns_blocks": graph.patterns_blocks, "plan_order": graph.plan_order, "contrast": repo.contrast,
    "diff_scope": repo.diff_scope,
}


def _one(given: dict[str, Any], env: Env) -> Result:
    name = given.get("op")
    if name not in OPS:
        return bad(f"The kit knows no assert op {name!r}.")
    try:
        return OPS[name](given, env)
    except KeyError as missing:
        return bad(f"The {name} op needs {missing}.")
    except ValueError as wrong:
        return bad(f"The {name} op cannot run: {wrong}.")


def run(given: dict[str, Any], env: Env) -> Result:
    """An assert's outcome over the bundle: `(pass | fail, what was found, where)`."""
    held = args(given, env.params)
    results = [_one({k: v for k, v in held.items() if k != "and"}, env)]
    results += [run(more, env) for more in held.get("and") or [] if isinstance(more, dict)]
    failed = [r for r in results if r[0] == "fail"]
    if failed:
        return "fail", " ".join(r[1] for r in failed), [a for r in failed for a in r[2]]
    return "pass", " ".join(r[1] for r in results), []
