"""Glyphh's default programs, run end to end on a real repository against a fake Glyphh."""

import json
from pathlib import Path

import pytest
from conftest import FakeGlyphh, git

from glyphh_sdk import cli


def run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, root: Path, *argv: str) -> tuple[int, dict]:
    monkeypatch.chdir(root)
    code = cli.main(["run", *argv], cwd=root)
    lines = capsys.readouterr().out.strip().splitlines()
    return code, json.loads(lines[-1]) if lines else {}


def test_start_step_branches_from_main_and_marks_the_step(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    fake.on("POST", r"/lifecycle/steps/api-keys$", lambda b: (200, {"status": "doing"}))
    code, out = run(monkeypatch, capsys, home, "start-step", "--step", "api-keys")
    assert (code, out) == (0, {"branch": "feat/api-keys"})
    assert git(home, "branch", "--show-current") == "feat/api-keys"
    permit = fake.bodies("/permits$")[0]
    assert permit["action"] == "branch" and permit["program"] == "glyphh/start-step"
    assert permit["hash"].startswith("sha256:") and permit["branch"] == "feat/api-keys"
    assert fake.bodies("/steps/api-keys$") == [{"branch": "feat/api-keys", "repo": "demo", "status": "doing"}]


def test_commit_then_open_pr(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    git(home, "switch", "-q", "-c", "feat/keys")
    (home / "keys.py").write_text("KEYS = []\n")
    code, out = run(monkeypatch, capsys, home, "commit", "--message", "add keys", "--files", "keys.py")
    assert code == 0 and out["files"] == ["keys.py"]
    assert git(home, "log", "-1", "--format=%s") == "feat: add keys"
    assert fake.bodies("/permits$")[-1]["files"] == ["keys.py"]
    fake.on("POST", r"/lifecycle/pull_requests$", lambda b: (200, {"number": 7, "url": "https://github.com/pr/7"}))
    code, out = run(monkeypatch, capsys, home, "open-pr", "--summary", "API keys")
    assert (code, out) == (0, {"number": 7, "url": "https://github.com/pr/7"})
    assert git(home, "ls-remote", "origin", "feat/keys")
    sent = fake.bodies("/pull_requests$")[0]
    assert sent["permit"] == "permit-pull_request" and sent["branch"] == "feat/keys"
    assert [b["action"] for b in fake.bodies("/permits$")][-2:] == ["pull_request", "push"]


def test_commit_writes_artifacts_from_glyphh(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    git(home, "switch", "-q", "-c", "feat/plan")
    fake.on("GET", r"/lifecycle/artifacts/plan$", lambda b: (200, {"files": {"plan.json": '{"phases": []}\n'}}))
    argv = ["commit", "--message", "the plan", "--artifacts", "plan", "--type", "docs"]
    code, out = run(monkeypatch, capsys, home, *argv)
    assert code == 0 and out["files"] == [".glyphh/artifacts/plan.json"]
    assert fake.bodies("/permits$")[-1]["artifacts"] == ["plan"]
    assert git(home, "log", "-1", "--format=%s") == "docs: the plan"


def test_nothing_is_committed_on_the_default_branch(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    (home / "x.py").write_text("x\n")
    code, out = run(monkeypatch, capsys, home, "commit", "--message", "x", "--files", "x.py")
    assert code == 2 and out["error"]["reason"] == "branch"
    assert fake.bodies("/permits$") == []


def test_a_permit_refused_stops_the_program(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    refusal = {"error": {"code": "E_CONFLICT", "reason": "held", "message": "The project is on hold."}}
    fake.on("POST", r"/lifecycle/permits$", lambda b: (409, refusal))
    git(home, "switch", "-q", "-c", "feat/held")
    (home / "y.py").write_text("y\n")
    code, out = run(monkeypatch, capsys, home, "commit", "--message", "y", "--files", "y.py")
    assert code == 2 and out["error"] == {"reason": "held", "message": "The project is on hold."}
    assert git(home, "log", "-1", "--format=%s") == "chore: set up Glyphh"
    assert fake.bodies("/program_runs/")[-1]["status"] == "failed"


def test_an_edited_default_refuses_to_run(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    program = home / ".glyphh" / "glyphh" / "programs" / "commit" / "program.py"
    program.write_text(program.read_text() + "\n# a change\n")
    code, out = run(monkeypatch, capsys, home, "open-pr", "--summary", "x")
    assert code == 2 and out["error"]["reason"] == "lock"
    assert "glyphh/programs/commit/program.py: edited" in out["error"]["message"]
    assert fake.calls == []


def test_inputs_are_checked_before_anything_runs(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    code, out = run(monkeypatch, capsys, home, "open-pr", "--summary", "x" * 121)
    assert code == 2 and "at most 120" in out["error"]["message"]
    code, out = run(monkeypatch, capsys, home, "open-pr", "--nonsense", "1")
    assert code == 2 and out["error"]["reason"] == "contract"


def test_sync_merges_the_default_branch(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    git(home, "switch", "-q", "-c", "feat/sync")
    git(home, "switch", "-q", "main")
    (home / "new.txt").write_text("n\n")
    git(home, "add", "new.txt")
    git(home, "commit", "-q", "-m", "on main")
    git(home, "push", "-q", "origin", "main")
    git(home, "switch", "-q", "feat/sync")
    code, out = run(monkeypatch, capsys, home, "sync", "--push")
    assert code == 0 and (home / "new.txt").exists()
    assert [b["action"] for b in fake.bodies("/permits$")] == ["commit", "push"]


def test_merge_release_and_stage_advance_ask_glyphh(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    fake.on("POST", r"/lifecycle/merges$", lambda b: (200, {"merged": True, "sha": "abc1234", "stage": "approval",
                                                           "waiting": []}))
    released = {"version": "1.1.0", "tags": {"demo": "v1.1.0"},
                "manifest_pull_request": {"number": 9, "url": "https://github.com/acme/demo/pull/9"}}
    fake.on("POST", r"/lifecycle/releases$", lambda b: (201, released))
    gates = {"stage": "build", "status": "working", "gates": [{"gate": "code_check", "outcome": "fail", "detail": "2"}]}
    fake.on("POST", r"/lifecycle/advance$", lambda b: (200, gates))
    merged = {"merged": True, "commit": "abc1234"}
    assert run(monkeypatch, capsys, home, "merge", "--number", "7") == (0, merged)
    assert fake.bodies("/merges$") == [{"permit": "permit-merge", "repo": "demo", "number": 7}]
    code, out = run(monkeypatch, capsys, home, "release")
    assert out == {"version": "1.1.0", "tags": ["demo=v1.1.0"], "manifest": "https://github.com/acme/demo/pull/9"}
    assert fake.bodies("/releases$") == [{"permit": "permit-tag", "version": None}]
    assert [b["action"] for b in fake.bodies("/permits$")] == ["merge", "tag"]
    code, out = run(monkeypatch, capsys, home, "stage-advance")
    assert out == {"stage": "build", "status": "working", "gates": ["code_check: fail (2)"]}


def test_glyphh_init_commits_glyphh_on_its_branch(fake: FakeGlyphh, repo: Path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(repo)
    assert cli.main(["init", "--project", "demo", "--org", "acme", "--name", "demo", "--server", "https://g.test"]) == 0
    capsys.readouterr()
    fake.on("POST", r"/lifecycle/pull_requests$", lambda b: (200, {"number": 1, "url": "https://github.com/pr/1"}))
    code, out = run(monkeypatch, capsys, repo, "glyphh-init")
    assert (code, out["branch"], out["number"]) == (0, "chore/glyphh-init", 1)
    committed = git(repo, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert ".glyphh/project.json" in committed and ".glyphh/glyphh.lock" in committed


def test_glyphh_update_repairs_an_edited_default(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    edited = home / ".glyphh" / "glyphh" / "programs" / "sync" / "program.py"
    edited.write_text("broken\n")
    git(home, "commit", "-q", "-am", "an edit by hand")
    git(home, "push", "-q", "origin", "main")
    fake.on("POST", r"/lifecycle/pull_requests$", lambda b: (200, {"number": 3, "url": "u3"}))
    code, out = run(monkeypatch, capsys, home, "glyphh-update")
    assert code == 0 and out["changed"] == [".glyphh/glyphh/programs/sync/program.py", ".glyphh/glyphh.lock"]
    assert git(home, "branch", "--show-current") == "chore/glyphh-update"
    assert "broken" not in edited.read_text()


def test_glyphh_update_with_nothing_to_change(fake: FakeGlyphh, home: Path, monkeypatch, capsys) -> None:
    assert run(monkeypatch, capsys, home, "glyphh-update") == (0, {"changed": []})
