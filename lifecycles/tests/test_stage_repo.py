"""The ops over the repository: patterns detected by their signatures, coverage and test reports, a build step's
change, the tokens' contrast, and a judge's citations checked."""

import json
from pathlib import Path

from conftest import git
from stage_spec import spec

from glyphh.stage import citations, detect, ops, repo
from glyphh.stage.paths import Env

POSTGRES = {"id": "glyphh/pattern/postgres", "detect": [
    {"kind": "dependency", "ecosystem": "pypi", "name": "psycopg2-binary"},
    {"kind": "dependency", "ecosystem": "npm", "name": "pg"},
    {"kind": "dependency", "ecosystem": "go", "name": "github.com/jackc/pgx"},
    {"kind": "dependency", "ecosystem": "cargo", "name": "tokio-postgres"},
    {"kind": "infra", "image": "postgres:*"},
    {"kind": "infra", "terraform": "aws_db_instance", "attribute": "engine", "value": "postgres"},
    {"kind": "infra", "fly": "postgres"},
    {"kind": "content", "regex": "postgres(ql)?://", "files": ["**/*.py"]},
    {"kind": "nonsense"}]}
GRAPH = {"name": "knowledge-graph", "detect": [{"kind": "file", "glob": "**/*.cypher"},
                                               {"kind": "infra", "terraform": "aws_neptune_cluster"},
                                               {"kind": "dependency", "ecosystem": "pypi", "name": "neo4j"}]}


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def code(root: Path) -> Path:
    return write(root, {
        "pyproject.toml": '[project]\ndependencies = ["Psycopg2_Binary>=2.9", "fastapi"]\n'
                          '[project.optional-dependencies]\ndev = ["pytest"]\n[dependency-groups]\nlint = ["ruff"]\n',
        "uv.lock": '[[package]]\nname = "neo4j"\n',
        "web/package.json": '{"dependencies": {"pg": "8"}}',
        "web/package-lock.json": '{"packages": {"node_modules/left-pad": {}}}',
        "go.mod": "require github.com/jackc/pgx/v5 v5.5.0\n",
        "Cargo.toml": '[dependencies]\ntokio-postgres = "0.7"\n',
        "compose.yaml": "services:\n  db:\n    image: postgres:16\n",
        "infra/main.tf": 'resource "aws_db_instance" "db" {\n  engine = "postgres"\n}\n'
                         'resource "aws_s3_bucket" "b" {}\n',
        "fly.toml": "[env]\n  DATABASE = 'postgres'\n",
        "graph/schema.cypher": "MATCH (n) RETURN n",
        "app/db.py": 'URL = "postgresql://localhost/app"\n',
        "node_modules/x/package.json": '{"dependencies": {"neo4j": "1"}}',
        "broken/pyproject.toml": "[project\n"})


def test_every_signature_kind_is_found(tmp_path: Path) -> None:
    found = detect.scan(code(tmp_path), [POSTGRES, GRAPH])
    by = {(f["pattern"], f["signature"]): f["file"] for f in found}
    assert by[("glyphh/pattern/postgres", "dependency:pypi:psycopg2-binary")] == "pyproject.toml"
    assert by[("glyphh/pattern/postgres", "dependency:npm:pg")] == "web/package.json"
    assert by[("glyphh/pattern/postgres", "dependency:go:github.com/jackc/pgx")] == "go.mod"
    assert by[("glyphh/pattern/postgres", "dependency:cargo:tokio-postgres")] == "Cargo.toml"
    assert by[("glyphh/pattern/postgres", "infra:image=postgres:*")] == "compose.yaml"
    assert by[("glyphh/pattern/postgres", "infra:terraform=aws_db_instance,attribute=engine,value=postgres")] == (
        "infra/main.tf")
    assert by[("glyphh/pattern/postgres", "infra:fly=postgres")] == "fly.toml"
    assert by[("glyphh/pattern/postgres", "content:postgres(ql)?://")] == "app/db.py"
    assert by[("glyphh/pattern/knowledge-graph", "file:**/*.cypher")] == "graph/schema.cypher"
    assert by[("glyphh/pattern/knowledge-graph", "dependency:pypi:neo4j")] == "uv.lock"
    assert not any("node_modules" in f["file"] for f in found)
    assert ("glyphh/pattern/knowledge-graph", "infra:terraform=aws_neptune_cluster") not in by
    assert detect._terraform('resource "aws_neptune_cluster" "g" {}\n', {"terraform": "aws_neptune_cluster"})


def test_detected_patterns_must_be_declared_or_dismissed(tmp_path: Path) -> None:
    held = Env(kind="architecture", root=spec(), repo=code(tmp_path), patterns=[POSTGRES, GRAPH])
    status, detail, at = ops.run({"op": "detect"}, held)
    assert status == "fail" and "glyphh/pattern/knowledge-graph" in detail and "graph/schema.cypher" in at
    assert held.bundle["_detected"]
    held.root["dismiss"] = [{"pattern": "glyphh/pattern/knowledge-graph@^1", "file": f, "reason": "a diagram only"}
                            for f in ("graph/schema.cypher", "uv.lock")]
    assert ops.run({"op": "detect"}, held)[0] == "pass"
    assert ops.run({"op": "detect", "direction": "declared"}, held)[0] == "pass"
    held.root["patterns"].append({"pattern": "glyphh/pattern/mobile@^1", "as": "app"})
    assert "glyphh/pattern/mobile" in ops.run({"op": "detect", "direction": "declared"}, held)[1]


COBERTURA = """<?xml version="1.0"?><coverage><packages><package><classes>
<class filename="src/app.py"><lines><line number="1" hits="1"/><line number="2" hits="0" branch="true"
condition-coverage="50% (1/2)"/><line number="3" hits="1"/></lines></class></classes></package></packages></coverage>"""
JUNIT = """<testsuite><testcase classname="tests.test_db" name="test_pg_migrations_from_empty"/>
<testcase classname="tests.test_db" name="test_kg_reconciliation"><failure/></testcase></testsuite>"""


def test_coverage_reports_of_each_format(tmp_path: Path) -> None:
    held = Env(kind="build", root={}, repo=tmp_path)
    assert "No coverage report" in ops.run({"op": "coverage", "line": 80}, held)[1]
    write(tmp_path, {"coverage.xml": COBERTURA})
    status, detail, _ = ops.run({"op": "coverage", "line": 60, "branch": 40}, held)
    assert status == "pass" and "lines 66.7%" in detail and "branches 50.0%" in detail
    assert "under 80%" in ops.run({"op": "coverage", "line": 80, "branch": 60}, held)[1]
    (tmp_path / "coverage.xml").unlink()
    doc = {"files": {"src/app.py": {"executed_lines": [1, 2], "missing_lines": [3],
                                    "summary": {"covered_branches": 3, "num_branches": 4}}}}
    write(tmp_path, {"coverage.json": json.dumps(doc)})
    assert ops.run({"op": "coverage", "line": 60, "branch": 75, "new_code": 0}, held)[0] == "pass"
    (tmp_path / "coverage.json").unlink()
    write(tmp_path, {"lcov.info": "SF:src/app.py\nDA:1,1\nDA:2,0\nBRDA:2,0,0,1\nBRDA:2,0,1,-\nend_of_record\n"})
    status, detail, _ = ops.run({"op": "coverage", "line": 50, "branch": 50}, held)
    assert status == "pass" and "lines 50.0%" in detail


def test_new_code_coverage_reads_the_branch_diff(repo: Path) -> None:
    git(repo, "switch", "-q", "-c", "feat/s2")
    write(repo, {"src/app.py": "a = 1\nb = 2\n"})
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "feat: app")
    write(repo, {"coverage.json": json.dumps({"files": {"src/app.py": {"executed_lines": [1], "missing_lines": [2]}}})})
    held = Env(kind="build", root={}, repo=repo)
    status, detail, _ = ops.run({"op": "coverage", "new_code": 90}, held)
    assert status == "fail" and "new-code coverage 50.0% under 90%" in detail
    assert "src/app.py" in repo_changed(repo)


def repo_changed(root: Path) -> list[str]:
    return repo.changed(root)


def test_tests_named_reads_passing_junit_cases(tmp_path: Path) -> None:
    held = Env(kind="build", root={}, repo=tmp_path, pattern={"tables": [{"name": "notes"}]})
    assert "No JUnit" in ops.run({"op": "tests_named", "ids": ["x"]}, held)[1]
    write(tmp_path, {"reports/junit.xml": JUNIT, "reports/other.xml": "<config/>"})
    assert ops.run({"op": "tests_named", "ids": ["pg_migrations_from_empty"]}, held)[0] == "pass"
    status, detail, at = ops.run({"op": "tests_named", "ids": ["kg-reconciliation"]}, held)
    assert status == "fail" and at == ["kg-reconciliation"]
    assert ops.run({"op": "tests_named", "ids": "_pattern.tables[].name"}, held)[2] == ["notes"]


def test_a_build_steps_change_stays_within_its_step(repo: Path) -> None:
    plan = {"phases": [{"steps": [{"id": "s2", "files": ["src/*.py"], "components": ["api"]}]}]}
    held = Env(kind="build", root={}, repo=repo, bundle={"_plan": plan, "_components": {"components": [
        {"id": "api", "path": "services/api"}]}})
    assert "No plan step" in ops.run({"op": "diff_scope"}, held)[1]
    git(repo, "switch", "-q", "-c", "feat/s2")
    write(repo, {"src/app.py": "x\n", "services/api/main.py": "y\n", ".glyphh/artifacts/plan.json": "{}"})
    assert ops.run({"op": "diff_scope", "max_outside": 0}, held)[0] == "pass"
    write(repo, {"docs/notes.md": "z\n"})
    status, detail, at = ops.run({"op": "diff_scope", "max_outside": 0}, held)
    assert status == "fail" and at == ["docs/notes.md"]
    assert ops.run({"op": "diff_scope", "max_outside": 1}, held)[0] == "pass"
    held.bundle["_step"] = "s2"
    assert ops.run({"op": "diff_scope", "max_outside": 1}, held)[0] == "pass"


def test_contrast_is_wcag() -> None:
    ux = {"tokens": {"colour": {"ink": "#000", "paper": {"value": "#ffffff"}, "muted": "#999999"},
                     "dark": {"muted": "#666666", "paper": "#000000"}}}
    held = Env(kind="ux", root=ux)
    assert round(repo.ratio("#000", "#fff") or 0, 1) == 21.0 and repo.ratio("red", "#fff") is None
    assert ops.run({"op": "contrast", "pairs": [["colour.ink", "colour.paper"]], "at_least": 4.5}, held)[0] == "pass"
    status, detail, _ = ops.run({"op": "contrast", "pairs": [["colour.muted", "colour.paper"],
                                                              ["dark.muted", "dark.paper"], ["colour.x", "colour.ink"]],
                                 "at_least": 4.5}, held)
    assert status == "fail" and "2.85:1, under 4.5:1" in detail and "not both hex colours" in detail
    assert ops.run({"op": "contrast", "pairs": [["ink", "paper"]]}, Env(kind="build", root={}, bundle={
        "_ux": {"ink": "#000", "paper": "#fff"}}))[0] == "pass"


def test_citations_must_point_somewhere_and_quote_it(tmp_path: Path) -> None:
    write(tmp_path, {"src/app.py": "def main():\n    return   'notes'\n"})
    held = Env(kind="architecture", root=spec(), repo=tmp_path)
    files = {"architecture.md": "# Arch\n## Decisions\nWe chose Postgres.\n## Risks\nOne.\n",
             "architecture.spec.json": spec()}
    sources = citations.Sources(held, files)
    good = {"citations": [{"at": "src/app.py:2", "quote": "return 'notes'"},
                          {"at": "decisions.ADR-2", "quote": "Managed Postgres"},
                          {"at": "architecture.md#Decisions", "quote": "We chose Postgres."},
                          {"at": "architecture.spec.json#components[1].id", "quote": "api"},
                          {"at": "src/app.py:1-1", "quote": "def main():"},
                          {"at": "context.purpose", "quote": "Notes for consultants."},
                          {"at": "architecture.md#Risks", "quote": "One."}]}
    assert citations.problems(good, sources) == []
    bad = {"citations": [{"at": "src/app.py:9", "quote": "x"}, {"at": "decisions.ADR-9", "quote": "x"},
                         {"at": "decisions.ADR-1", "quote": "not there"}, {"quote": "x"},
                         {"at": "components[9]", "quote": "x"}, {"at": "context.purpose.x", "quote": "x"}]}
    found = citations.problems(bad, sources)
    assert len(found) == 6 and "not at decisions.ADR-1" in found[2]
    assert citations.problems({}, sources) == ["it cites nothing"]
    assert citations.section([1, 2], "[1]") == 2 and citations.section({"a": [{"name": "n"}]}, "a.n") == {"name": "n"}
