"""The assert ops over the artifact bundle: each passes on a spec that meets it and fails, saying why, on one that
does not."""

from pathlib import Path
from typing import Any

import pytest
from stage_spec import PLAN, VIEWER, spec

from glyphh.stage import expr, ops, paths
from glyphh.stage.paths import Env


def env(root: Any = None, kind: str = "architecture", **extra: Any) -> Env:
    held = Env(kind=kind, root=spec() if root is None else root, bundle={"_viewer": VIEWER, "_plan": PLAN})
    for key, value in extra.items():
        setattr(held, key, value)
    return held


def outcome(assertion: dict[str, Any], at: Env) -> str:
    return ops.run(assertion, at)[0]


NAMED = [
    {"op": "latency_budget"}, {"op": "availability_composite"}, {"op": "timeouts_fit"},
    {"op": "recovery_rpo_rto", "stores": "components[]", "where": "kind == 'store'"}, {"op": "sync_cycle"},
    {"op": "sync_depth", "at_most": 4}, {"op": "reachable"}, {"op": "viewer_map"},
    {"op": "boundaries", "require": ["authz"]}, {"op": "stride", "categories": ["spoofing", "tampering"]},
    {"op": "fmea", "store_modes": ["unavailable", "data-lost"]}, {"op": "adr_coverage", "risk_threshold": 12},
    {"op": "cost_sum", "lines": "cost.lines[]", "totals": "cost.total_monthly"},
    {"op": "risk_threshold", "threshold": 12},
    {"op": "single_owner"}, {"op": "untraced_paths", "at_most": 1}, {"op": "spof", "from_target": 99.5},
    {"op": "patterns_blocks"}, {"op": "plan_order"},
]


@pytest.mark.parametrize("assertion", NAMED, ids=[a["op"] for a in NAMED])
def test_each_named_op_passes_on_a_spec_that_meets_it(assertion: dict[str, Any]) -> None:
    result = ops.run(assertion, env())
    assert result[0] == "pass", result[1]


def test_pattern_ops_run_over_one_declaration() -> None:
    held = env(pattern=spec()["patterns"][0], scope=["db"])
    for assertion in ({"op": "connection_budget", "headroom": 0.8}, {"op": "statement_timeouts", "max": 30000},
                      {"op": "recovery_rpo_rto", "pitr_days": 7}, {"op": "single_owner"},
                      {"op": "fmea", "modes": ["replica-lag"]}):
        assert ops.run(assertion, held)[0] == "pass", assertion
    held.pattern = {"truth": "projection", "sources": ["db"], "rebuild": {"procedure": "replay", "minutes": 30}}
    assert ops.run({"op": "rebuild_rto"}, held)[0] == "pass"
    held.pattern = {"truth": "record"}
    assert ops.run({"op": "rebuild_rto"}, held)[0] == "pass"


def broken(change: Any) -> Env:
    held = spec()
    change(held)
    return env(held)


def test_arithmetic_fails_with_the_numbers() -> None:
    def slow(s: dict) -> None:
        s["components"][1]["latency_budget_ms"] = 500
    status, detail, _ = ops.run({"op": "latency_budget"}, broken(slow))
    assert status == "fail" and "720 ms, over the target 300 ms" in detail
    status, detail, _ = ops.run({"op": "timeouts_fit"}, broken(lambda s: s["interfaces"][0].update(timeout_ms=100)))
    assert status == "fail" and "100 ms × 2 = 200 ms, over the caller's budget 90 ms" in detail
    assert "without backoff" in ops.run({"op": "timeouts_fit"}, broken(lambda s: s["interfaces"][0].update(
        backoff="fixed")))[1]
    assert "no timeout" in ops.run({"op": "timeouts_fit"}, broken(lambda s: s["interfaces"][0].pop("retries")))[1]
    assert "no latency budget" in ops.run({"op": "latency_budget"}, broken(
        lambda s: s["components"][0].pop("latency_budget_ms")))[1]
    assert "names no path" in ops.run({"op": "latency_budget"}, broken(lambda s: s["quality"][0].pop("path")))[1]
    status, detail, _ = ops.run({"op": "availability_composite"}, broken(
        lambda s: s["components"][2]["availability"].update(value=99.0)))
    assert status == "fail" and "under 99.9%" in detail
    assert "with its source" in ops.run({"op": "availability_composite"}, broken(
        lambda s: s["components"][2]["availability"].pop("source")))[1]


def test_recovery_and_spof_fail() -> None:
    status, detail, _ = ops.run({"op": "recovery_rpo_rto"}, broken(
        lambda s: s["components"][2]["backup"].update(interval_minutes=60, restore_minutes=120)))
    assert status == "fail" and "backups every 60" in detail and "restore of 120" in detail
    assert ops.run({"op": "recovery_rpo_rto"}, broken(lambda s: s["quality"].pop()))[0] == "fail"
    one = broken(lambda s: s["deployment"][1]["instances"].update(min=1))
    assert ops.run({"op": "spof"}, one)[0] == "fail"
    assert ops.run({"op": "spof", "from_target": 99.99}, one)[0] == "pass"
    held = env(pattern={"recovery": {"pitr_days": 1}}, scope=["db"])
    status, detail, _ = ops.run({"op": "recovery_rpo_rto", "pitr_days": 7}, held)
    assert status == "fail" and "keeps 1 days, under 7" in detail and "unstated time" in detail


def test_cost_and_risk_fail() -> None:
    wrong = broken(lambda s: s["cost"]["lines"][0].update(monthly=25))
    assert "2 × 10 is not 25" in ops.run({"op": "cost_sum", "totals": "cost.total_monthly"}, wrong)[1]
    assert "not the total 30" in ops.run({"op": "cost_sum", "totals": "cost.total_monthly"}, broken(
        lambda s: s["cost"].update(total_monthly={"production": 30})))[1]
    unknown = broken(lambda s: s["cost"]["lines"][0].update(unit_price="unknown"))
    assert "price unknown" in ops.run({"op": "cost_sum"}, unknown)[1]
    assert "needs a quantity" in ops.run({"op": "cost_sum"}, broken(lambda s: s["cost"]["lines"][0].pop("source")))[1]
    assert ops.run({"op": "cost_sum"}, broken(lambda s: s["cost"].update(lines=[])))[0] == "fail"
    assert "(16)" in ops.run({"op": "risk_threshold"}, broken(lambda s: s["risks"][0].update(mitigation="")))[1]


def test_graph_ops_fail() -> None:
    def cycle(s: dict) -> None:
        s["interfaces"].append({"id": "I-db-web", "from": "db", "to": "web", "style": "sync"})
    status, detail, _ = ops.run({"op": "sync_cycle"}, broken(cycle))
    assert status == "fail" and "→" in detail
    assert ops.run({"op": "sync_depth", "at_most": 1}, env())[0] == "fail"
    untraced = broken(lambda s: s["observability"].update(traces={}))
    assert ops.run({"op": "untraced_paths", "at_most": 1}, untraced)[0] == "fail"
    assert ops.run({"op": "untraced_paths", "at_most": 2}, untraced)[0] == "pass"
    lost = broken(lambda s: s["components"].append({"id": "cron", "kind": "job", "item": "cron"}))
    assert "cron" in ops.run({"op": "reachable"}, lost)[1]
    status, detail, _ = ops.run({"op": "viewer_map"}, lost)
    assert status == "fail" and "cron is not on the viewer" in detail
    assert "cron is in no boundary" in ops.run({"op": "boundaries"}, lost)[1]
    twice = broken(lambda s: s["boundaries"][0]["components"].append("api"))
    assert "api is in two boundaries" in ops.run({"op": "boundaries"}, twice)[1]
    assert "with no authz" in ops.run({"op": "boundaries", "require": ["authz"]}, broken(
        lambda s: s["interfaces"][0].pop("authz")))[1]
    writes = broken(lambda s: s["interfaces"][0].update(writes=True, entities=["D-note"]))
    assert "I-web-api writes D-note" in ops.run({"op": "single_owner"}, writes)[1]
    blocks = broken(lambda s: s["patterns"][0].update(blocks=["pg-block"]))
    assert ops.run({"op": "patterns_blocks"}, blocks)[0] == "fail"
    blocks.bundle["_blocks"] = [{"id": "pg-block"}]
    assert ops.run({"op": "patterns_blocks"}, blocks)[0] == "pass"


def test_plan_order_fails_on_a_later_or_unknown_step() -> None:
    plan = {"phases": [{"steps": [{"id": "a", "after": ["b"]}, {"id": "b", "after": ["zz"]}]}]}
    status, detail, _ = ops.run({"op": "plan_order"}, Env(kind="plan", root=plan))
    assert status == "fail" and "a waits on b, which comes later" in detail and "which is no step" in detail


def test_table_ops_fail() -> None:
    held = broken(lambda s: s["threats"].pop())
    assert "no tampering threat" in ops.run({"op": "stride", "categories": ["spoofing", "tampering"]}, held)[1]
    held = broken(lambda s: s["threats"][0].update(mitigation="C-9"))
    assert "names no control" in ops.run({"op": "stride", "categories": ["spoofing"]}, held)[1]
    held = broken(lambda s: s.update(failures=[f for f in s["failures"] if f["mode"] != "data-lost"]))
    assert "db has no data-lost mode" in ops.run({"op": "fmea", "store_modes": ["unavailable", "data-lost"]}, held)[1]
    held = broken(lambda s: s["failures"][0].pop("recovery"))
    assert "has no recovery" in ops.run({"op": "fmea"}, held)[1]
    held = broken(lambda s: s.update(failures=[]))
    assert "web has no failure mode" in ops.run({"op": "fmea"}, held)[1]
    pattern = env(pattern={}, scope=["db"])
    assert "no primary-failover" in ops.run({"op": "fmea", "modes": ["primary-failover"]}, pattern)[1]
    held = broken(lambda s: s["components"][0].update(adr="ADR-9"))
    assert "names ADR-9, which is no ADR" in ops.run({"op": "adr_coverage"}, held)[1]
    held = broken(lambda s: s["risks"][0].update(acceptance="the owner accepts"))
    assert ops.run({"op": "adr_coverage"}, held)[0] == "pass"
    held = broken(lambda s: s.update(decisions=[{"id": "ADR-1"}, {"id": "ADR-2"}]) or s["risks"][0].update(
        acceptance="yes"))
    assert "accepted risk R-1 names no ADR" in ops.run({"op": "adr_coverage"}, held)[1]


def test_pattern_ops_fail() -> None:
    held = env(pattern={"connections": {"max_connections": 20, "pools": {"api": 8}}}, scope=["db"])
    status, detail, _ = ops.run({"op": "connection_budget", "headroom": 0.8}, held)
    assert status == "fail" and "4 × 8 (api)" in detail and "> 0.8 × 20 = 16" in detail and "no pooler" in detail
    assert ops.run({"op": "connection_budget"}, env(pattern={}, scope=["db"]))[0] == "fail"
    roles = {"roles": [{"kind": "app", "owner": "api", "component": "api", "statement_timeout_ms": 90000,
                        "idle_in_transaction_timeout_ms": 1}, {"kind": "app", "owner": "jobs"}]}
    status, detail, _ = ops.run({"op": "statement_timeouts", "max": 30000}, env(pattern=roles, scope=["db"]))
    assert "over 30000 ms" in detail and "over its component's budget 80 ms" in detail and "jobs sets no" in detail
    assert "no application role" in ops.run({"op": "statement_timeouts"}, env(pattern={}, scope=[]))[1]
    assert ops.run({"op": "rebuild_rto"}, env(pattern={}, scope=[]))[0] == "fail"
    slow = {"truth": "projection", "rebuild": {"minutes": 600}}
    status, detail, _ = ops.run({"op": "rebuild_rto"}, env(pattern=slow, scope=[]))
    assert "names no sources" in detail and "600 minutes against an RTO of 60" in detail
    held = env(pattern={"schemas": [{"owner": "web"}]}, scope=["db"])
    assert ops.run({"op": "single_owner"}, held)[0] == "fail"


def test_generic_ops() -> None:
    held = env()
    assert outcome({"op": "fields", "path": "components[]", "fields": ["id", "backup.interval_minutes"],
                    "where": "kind == 'store'"}, held) == "pass"
    status, detail, at = ops.run({"op": "fields", "path": "components[]", "fields": ["backup.scheme"]}, held)
    assert status == "fail" and "components[0].backup.scheme" in at
    assert outcome({"op": "count", "path": "decisions[].alternatives", "at_least": 2}, held) == "pass"
    assert "1 at decisions[0].alternatives, fewer than 2" in ops.run(
        {"op": "count", "path": "decisions[].alternatives", "at_least": 2}, broken(
            lambda s: s["decisions"][0]["alternatives"].pop()))[1]
    assert outcome({"op": "count", "path": "components[]", "at_most": 2}, held) == "fail"
    assert outcome({"op": "count", "path": "components[].kind", "distinct": True, "at_least": 3}, held) == "pass"
    assert outcome({"op": "covers", "path": "quality[].attribute", "values": ["latency", "cost"]}, held) == "fail"
    assert outcome({"op": "within", "path": "components[].kind", "values": ["service", "store", "frontend"]},
                   held) == "pass"
    assert outcome({"op": "within", "path": "components[].kind", "values": ["service"]}, held) == "fail"
    assert outcome({"op": "no_terms", "paths": ["context.purpose"], "terms": ["scalable"]}, held) == "pass"
    assert "'consultants' at context.purpose" in ops.run(
        {"op": "no_terms", "paths": ["context"], "terms": ["consultants"]}, held)[1]
    assert outcome({"op": "no_terms", "paths": ["context"], "terms": []}, held) == "pass"
    assert outcome({"op": "sentences", "path": "context.purpose", "at_most": 1}, held) == "fail"
    assert outcome({"op": "refs", "path": "trace[].met_by", "to": "components[].id"}, held) == "pass"
    assert outcome({"op": "refs", "path": "context.requirements[]", "to": ["components[].id"]}, held) == "fail"
    assert outcome({"op": "unique", "path": "components[].id"}, held) == "pass"
    assert outcome({"op": "unique", "path": "components[].build"}, held) == "fail"
    assert outcome({"op": "traced", "ids": "components[].id", "by": "trace[].met_by", "or_in": ["data[].owner"]},
                   held) == "pass"
    assert outcome({"op": "traced", "ids": "components[].id", "by": ["trace[].met_by"]}, held) == "fail"
    assert outcome({"op": "expr", "test": "len(components) == 3 and count(components, build == 'built') == 2"},
                   held) == "pass"
    assert outcome({"op": "expr", "test": "len(components) == 4"}, held) == "fail"
    assert outcome({"op": "expr", "path": "interfaces[].errors", "test": "exists(errors)"}, held) == "pass"
    assert outcome({"op": "expr", "path": "interfaces[]", "where": "style == 'sync'", "test": "timeout_ms < 30"},
                   held) == "fail"


def test_params_substitute_and_and_ops_all_must_pass() -> None:
    held = env()
    held.params = {"least": 2, "names": ["web"]}
    assert outcome({"op": "count", "path": "components[]", "at_least": "{least}"}, held) == "pass"
    status, detail, _ = ops.run({"op": "expr", "test": "len(components) > 0", "and": [
        {"op": "covers", "path": "components[].id", "values": "{names}"},
        {"op": "count", "path": "components[]", "at_least": 9}]}, held)
    assert status == "fail" and "fewer than 9" in detail
    assert paths.sub("at least {least} of {names} or {other}", held.params) == 'at least 2 of ["web"] or {other}'


def test_unknown_ops_and_missing_arguments_fail_naming_them() -> None:
    assert ops.run({"op": "guess"}, env()) == ("fail", "The kit knows no assert op 'guess'.", [])
    assert "needs 'path'" in ops.run({"op": "fields", "fields": ["id"]}, env())[1]
    assert "cannot run" in ops.run({"op": "expr", "test": "__import__('os')"}, env())[1]


def test_schema_headings_and_files(tmp_path: Path) -> None:
    schema = {"type": "object", "required": ["context"], "properties": {"context": {"type": "object"}}}
    held = env(artifact={"root": "architecture.spec.json", "schema": schema,
                         "sections": ["Context", "Quality"]}, repo=tmp_path)
    assert outcome({"op": "schema"}, held) == "pass"
    held.root = {"context": 3}
    assert "context: 3 is not of type 'object'" in ops.run({"op": "schema"}, held)[1]
    held.root = None
    assert "not written yet" in ops.run({"op": "schema"}, held)[1]
    assert "no schema" in ops.run({"op": "schema"}, env())[1]
    held.root = spec()
    held.bundle["_requirements"] = {"requirements": [{"id": "R-01"}]}
    held.prose ="# Architecture\n## Context\nIt answers R-01 with web.\n## Quality attributes\nQ-lat holds.\n"
    assert outcome({"op": "headings"}, held) == "pass", ops.run({"op": "headings"}, held)
    held.prose = "## Quality\nSee ADR-77.\n"
    status, detail, _ = ops.run({"op": "headings"}, held)
    assert "Context" in detail and "ADR-77" in detail and status == "fail"
    (tmp_path / "schema.json").write_text("{}")
    held.root = {"files": ["schema.json", "gone.json"]}
    assert ops.run({"op": "files_exist", "path": "files[]"}, held)[2] == ["gone.json"]


def test_paths_read_other_artifacts_and_the_pattern() -> None:
    held = env(bundle={"_requirements": {"requirements": [{"id": "R-01", "priority": "must"}, {"id": "R-02"}]}},
               pattern={"ontology": {"nodes": [{"key": "Person"}]}}, scope=["db"])
    assert paths.flat("_requirements.requirements[].id", held) == ["R-01", "R-02"]
    assert paths.flat("_pattern.ontology.nodes[].key", held) == ["Person"]
    assert paths.values("context.purpose", held)[0][0] == "context.purpose"
    assert held.names()["_scope"] == ["db"] and paths.dig({"a": {"b": 1}}, "a.b") == 1
    assert outcome({"op": "traced", "ids": "_requirements.requirements[].id", "by": "context.requirements",
                    "where": "priority == 'must'"}, held) == "pass"
    assert Env(kind="plan", root=[], bundle={"_architecture": {"a": 1}}).architecture() == {"a": 1}
    assert paths.found("x[]", Env(kind="plan", root=[])) == []


def test_expressions_match_the_server() -> None:
    scope = {"items": [{"n": 2}, {"n": 3}], "_scope": ["a"], "rows": [{"id": "a"}, {"component": "b"}]}
    assert expr.evaluate("sum(items, n) == 5 and all(items, n > 1) and any(items, n == 3)", scope)
    assert expr.evaluate("count(items) == 2 and len('ab') == 2 and startswith('abc', 'a')", scope)
    assert expr.evaluate("len(scoped(rows)) == 1 and not exists(missing) and -1 < 0", scope)
    assert expr.evaluate("1 / 0 == 0 and ('x' < 1) == false and 3 - 1 * 2 == 1 and null == None", scope)
    assert expr.evaluate("'a' in ['a'] and 'b' not in 'a' and 1 != 2 and len(3) == 0", scope)
    assert expr.holds(None, {}) and expr.problems(" ", "x") == ["x: must be an expression"]
    assert expr.problems("(", "x")[0].startswith("x: does not parse")
    assert "only any" in expr.problems("open('f')", "x")[0]
    assert "no named arguments" in expr.problems("len(x=1)", "x")[0]
    assert "Lambda is not allowed" in expr.problems("lambda: 1", "x")[0]
    with pytest.raises(ValueError, match="Lambda"):
        expr.evaluate("lambda: 1", {})
