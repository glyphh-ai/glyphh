"""A stage program run end to end on a real repository against a fake Glyphh: the phases in order, the stops, the
detected patterns, the judges' citations checked, and `glyphh check` for one check."""

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import FakeGlyphh
from stage_spec import VIEWER, spec

from glyphh import cli
from glyphh.stage import engine

BASE = "glyphh/stage/architecture"
PY = 'python -c "'  # the same on every runner's shell
SCHEMA = {"type": "object", "required": ["context", "components"]}


def rule(name: str, checks: list[dict[str, Any]], severity: str = "high", **extra: Any) -> dict[str, Any]:
    return {"id": f"{BASE}#{name}", "layer": "base", "severity": severity, "params": {}, "checks": checks,
            "scope": None, **extra}


def script(name: str, phase: str, **extra: Any) -> dict[str, Any]:
    return {"id": name, "kind": "script", "phase": phase, **extra}


RULES = [
    rule("arch-schema", [script("arch-spec-schema", "structure", **{"assert": {"op": "schema"}})]),
    rule("qa-set", [script("qa-count", "completeness", **{"assert": {"op": "count", "path": "quality[]",
                                                                      "at_least": "{min_quality}"}})],
         params={"min_quality": 3}),
    rule("cmp-reached", [script("reach", "graph", **{"assert": {"op": "reachable"}}),
                         {"id": "judge-it", "kind": "agent", "phase": "judge"}]),
    rule("res-latency", [script("lat", "arithmetic", **{"assert": {"op": "latency_budget"}}),
                         script("never", "arithmetic", applies_when="len(components) > 99", run="false")]),
    rule("only-big", [script("big", "references", run="false")], applies_when="len(components) > 99"),
    rule("arch-patterns", [script("detect", "repository", **{"assert": {"op": "detect"}}),
                           script("shell", "repository", run=f"{PY}exit(0 if {{n}} == 3 else 1)\"")],
         params={"n": 3}),
    {"id": "glyphh/pattern/postgres#pg-connection-budget", "layer": "pattern:postgres", "severity": "high",
     "params": {"connection_headroom": 0.8}, "scope": {"db": ["db"]},
     "checks": [script("pg-conn", "arithmetic", **{"assert": {"op": "connection_budget",
                                                               "headroom": "{connection_headroom}"}})]},
]
FINISHED = {"decision": "fail", "failed": [{"rule": f"{BASE}#res-latency", "why": "over budget"}],
            "judges": [{"rule": f"{BASE}#cmp-reached"}]}


def serve(fake: FakeGlyphh, rules: list[dict[str, Any]], record: dict[str, Any] | None = None) -> None:
    standard = {"id": "stage/architecture", "stage": "architecture", "artifact": {
        "root": "architecture.spec.json", "schema": SCHEMA, "sections": ["Context"]},
        "checks": [c for r in rules for c in r["checks"]]}
    fake.on("GET", r"/v1/projects/demo/standards/architecture$",
            lambda b: (200, {"hash": "sha256:eff", "standard": {"kind": "architecture", "rules": rules}}))
    fake.on("GET", r"/v1/standards/glyphh/stage/architecture$", lambda b: (200, {"standard": standard}))
    fake.on("GET", r"/v1/patterns$", lambda b: (200, {"patterns": [{"name": "postgres"}]}))
    fake.on("GET", r"/v1/patterns/postgres$", lambda b: (200, {"id": "glyphh/pattern/postgres", "detect": [
        {"kind": "dependency", "ecosystem": "pypi", "name": "psycopg"}]}))
    fake.on("GET", r"/lifecycle/artifacts/requirements$",
            lambda b: (200, {"files": {"requirements.json": '{"requirements": [{"id": "R-01"}]}'}}))
    fake.on("POST", r"/lifecycle/stage_programs$", lambda b: (200, {"id": "spr-1"}))
    fake.on("PATCH", r"/lifecycle/stage_programs/spr-1$",
            lambda b: (200, FINISHED if b.get("finished") else {"phase": b.get("phase")}))
    fake.on("GET", r"/lifecycle/stage_programs/spr-1$", lambda b: (200, record or {}))


def patched(fake: FakeGlyphh) -> list[dict[str, Any]]:
    return [b for m, p, b in fake.calls if m == "PATCH" and p.endswith("/stage_programs/spr-1")]


def artifacts(home: Path, root: dict[str, Any]) -> None:
    folder = home / ".glyphh" / "artifacts"
    (folder / "architecture.spec.json").write_text(json.dumps(root))
    (folder / "architecture.json").write_text(json.dumps(VIEWER))
    (folder / "architecture.md").write_text("# Architecture\n## Context\nIt answers R-01.\n")
    (home / "pyproject.toml").write_text('[project]\ndependencies = ["psycopg>=3"]\n')


def run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, home: Path, *argv: str) -> tuple[int, dict,
                                                                                                         str]:
    monkeypatch.chdir(home)
    code = cli.main(["run", "stage-architecture", *argv], cwd=home)
    done = capsys.readouterr()
    lines = done.out.strip().splitlines()
    return code, json.loads(lines[-1]) if lines else {}, done.err


def test_a_full_run_sends_every_phase_then_finishes(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    record = {"judges": [{"rule": f"{BASE}#cmp-reached", "output": {"citations": [
        {"at": "context.purpose", "quote": "Notes for consultants."}, {"at": "nowhere", "quote": "x"}]}}]}
    serve(fake, RULES, record)
    artifacts(home, spec())
    code, out, err = run(monkeypatch, capsys, home)
    assert code == 0, err
    assert out == {"run": "spr-1", "decision": "fail", "rules": 7, "failed": [f"{BASE}#res-latency"]}
    started = fake.bodies("/stage_programs$")[0]
    assert started["program"] == "glyphh/stage-architecture" and started["version"] == "1.0.0"
    assert started["effective_hash"] == "sha256:eff" and started["hash"].startswith("sha256:")
    assert list(started["commits"]) == ["demo"] and len(started["commits"]["demo"]) == 40 and "only" not in started
    patches = patched(fake)
    assert [p.get("phase") for p in patches] == [*engine.PHASES, None]
    sent = {c["check"]: c for p in patches for c in p.get("checks", [])}
    assert sent["arch-spec-schema"]["outcome"] == "pass" and sent["qa-count"]["outcome"] == "pass"
    assert sent["shell"]["outcome"] == "pass" and 'exit(0 if 3 == 3 else 1)"` exited 0' in sent["shell"]["detail"]
    assert sent["pg-conn"]["outcome"] == "pass" and sent["pg-conn"]["detail"].startswith("db: ")
    assert sent["detect"]["outcome"] == "pass" and "never" not in sent and "big" not in sent
    assert patches[-2]["detected"] == [{"pattern": "glyphh/pattern/postgres", "signature": "dependency:pypi:psycopg",
                                        "file": "pyproject.toml"}]
    citations = patches[-1]["citations"]
    assert patches[-1]["finished"] is True and len(citations[f"{BASE}#cmp-reached"]) == 1
    assert "Run stage_judge for architecture glyphh/stage/architecture#cmp-reached" in err
    assert "fail glyphh/stage/architecture#res-latency — over budget" in err


def test_a_structure_failure_stops_the_run(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    serve(fake, RULES)
    artifacts(home, {"quality": []})
    code, out, err = run(monkeypatch, capsys, home, "--only", "arch-schema", "--only", "qa-set")
    assert code == 0 and out["rules"] == 2
    patches = patched(fake)
    assert [p.get("phase") for p in patches] == ["structure", None] and patches[-1]["citations"] == {}
    assert fake.bodies("/stage_programs$")[0]["only"] == ["arch-schema", "qa-set"]
    assert "Stopped after structure" in err


def test_a_high_completeness_failure_stops_but_a_low_one_does_not(fake: FakeGlyphh, home: Path, monkeypatch,
                                                                   capsys) -> None:
    low = [rule("qa-set", RULES[1]["checks"], severity="low", params={"min_quality": 9}), RULES[2]]
    serve(fake, low)
    artifacts(home, spec())
    run(monkeypatch, capsys, home)
    assert [p.get("phase") for p in patched(fake)] == [*engine.PHASES, None]
    fake.calls.clear()
    serve(fake, [rule("qa-set", RULES[1]["checks"], params={"min_quality": 9}), RULES[2]])
    run(monkeypatch, capsys, home)
    assert [p.get("phase") for p in patched(fake)] == ["structure", "completeness", None]


def test_glyphh_check_computes_one_check(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    serve(fake, RULES)
    artifacts(home, spec())
    monkeypatch.chdir(home)
    assert cli.main(["check", f"{BASE}#qa-count"], cwd=home) == 0
    assert "qa-count: pass: 3 at quality[]." in capsys.readouterr().out
    assert cli.main(["check", f"{BASE}#lat"], cwd=home) == 0
    assert cli.main(["check", f"{BASE}#never"], cwd=home) == 0
    assert "does not apply" in capsys.readouterr().out
    assert cli.main(["check", f"{BASE}#judge-it"], cwd=home) == 2
    assert cli.main(["check", f"{BASE}#nope"], cwd=home) == 2
    assert "has no check 'nope'" in capsys.readouterr().err
    artifacts(home, {"quality": []})
    assert cli.main(["check", f"{BASE}#qa-count"], cwd=home) == 1


def test_a_check_in_no_effective_standard_is_refused(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    serve(fake, [])
    fake.on("GET", r"/v1/standards/glyphh/discipline/testing$", lambda b: (200, {"checks": [
        {"id": "t", "kind": "script", "stages": ["build"]}]}))
    fake.on("GET", r"/v1/projects/demo/standards/build$", lambda b: (200, {"hash": "h", "rules": []}))
    monkeypatch.chdir(home)
    assert cli.main(["check", "glyphh/discipline/testing#t"], cwd=home) == 2
    assert "in none of this project's effective standards" in capsys.readouterr().err
    assert cli.main(["check", "lifecycle"], cwd=home) == 2


def test_commands_time_out_and_fail_with_their_output(tmp_path: Path) -> None:
    said = engine.command(f"{PY}print('nope'); exit(3)\"", {}, tmp_path)[1]
    assert said.endswith("exited 3: nope")
    assert "ran past 1 s" in engine.command(f"{PY}import time; time.sleep(5)\"", {}, tmp_path, timeout=1)[1]
    assert engine.command(f"{PY}exit(0 if '{{xs}}' == 'a,b' else 1)\"", {"xs": ["a", "b"]}, tmp_path)[0] == "pass"
    assert engine.parsed("x.json", "{") is None and engine.parsed("x.md", "# x") == "# x"
    assert engine.load(tmp_path / "none") == {}
