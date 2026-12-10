"""The `glyphh-sdk` command, and the SDK's own refusals around a program."""

import json
from pathlib import Path

import pytest
from conftest import FakeGlyphh, git

from glyphh_sdk import Program, cli, install, resources
from glyphh_sdk.bounded import BoundGit, artifact_types
from glyphh_sdk.context import Context, Permit
from glyphh_sdk.errors import ContractRefused, GlyphhError

DEFAULTS = resources.defaults_root()


def test_init_pointer_verify_hash_check(repo: Path, capsys: pytest.CaptureFixture) -> None:
    args = ["init", "--project", "demo", "--org", "acme", "--name", "web", "--home", "acme/server"]
    assert cli.main(args, cwd=repo) == 0
    assert cli.main(["verify"], cwd=repo) == 1
    assert cli.main(["check", "lifecycle", str(DEFAULTS / "lifecycles/adlc/lifecycle.json")]) == 0
    assert cli.main(["check", "program", str(DEFAULTS / "programs/commit")]) == 0
    assert cli.main(["hash", str(DEFAULTS / "programs/commit")]) == 0
    assert cli.main(["hash", str(DEFAULTS / "lifecycles/adlc/lifecycle.json")]) == 0
    assert cli.main(["hash", str(DEFAULTS / "programs/commit/program.py")]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert printed[0] == ".glyphh/project.json" and all(p.startswith("sha256:") for p in printed[-3:])


def test_init_home_with_other_repos_then_upgrade(repo: Path, capsys: pytest.CaptureFixture) -> None:
    args = ["init", "--project", "demo", "--org", "acme", "--name", "server", "--repo", "web=acme/web"]
    assert cli.main(args, cwd=repo) == 0
    doc = json.loads((repo / ".glyphh/project.json").read_text())
    assert doc["repos"] == [{"repo": f"acme/{repo.name}", "name": "server"}, {"repo": "acme/web", "name": "web"}]
    assert cli.main(["verify"], cwd=repo) == 0
    assert cli.main(["upgrade"], cwd=repo) == 0
    assert "current" in capsys.readouterr().out


def test_run_an_unknown_program(home: Path) -> None:
    assert cli.main(["run", "nope"], cwd=home) == 2


def test_sign_in_uses_the_project_server(fake: FakeGlyphh, home: Path, tmp_path: Path, monkeypatch) -> None:
    start = {"device_code": "d", "user_code": "u", "verification_uri_complete": "v", "interval": 0, "expires_in": 60}
    fake.on("POST", "/v1/device/code$", lambda b: (200, start))
    fake.on("POST", "/v1/device/token$", lambda b: (200, {"access_token": "t"}))
    assert cli.main(["sign-in"], cwd=home) == 0
    assert fake.calls[0][1] == "/v1/device/code"
    assert cli.main(["sign-in"], cwd=tmp_path) == 0


def context(fake: FakeGlyphh, home: Path, program: str = "open-pr") -> Context:
    from glyphh_sdk import contract, hashing, project
    from glyphh_sdk.client import Client

    folder = DEFAULTS / "programs" / program
    ctx = Context(project=project.load(home), contract=contract.load(folder), hash=hashing.program_dir_hash(folder),
                  client=Client("https://glyphh.test", "t"))
    ctx.git = BoundGit(ctx)
    return ctx


def test_the_contract_bounds_every_action(fake: FakeGlyphh, home: Path) -> None:
    ctx = context(fake, home)
    with pytest.raises(ContractRefused) as refused:
        ctx.permit("tag")
    assert "does not allow" in refused.value.message and fake.calls == []
    git(home, "switch", "-q", "-c", "feat/x")
    with pytest.raises(ContractRefused):
        ctx.git.commit(["x.py"], "feat: x")
    with pytest.raises(ContractRefused):
        ctx.git.push("main")
    with pytest.raises(GlyphhError):
        ctx.fail("stop")
    assert ctx.repo_name == "demo"


def test_commit_bounds(fake: FakeGlyphh, home: Path) -> None:
    ctx = context(fake, home, "commit")
    git(home, "switch", "-q", "-c", "feat/y")
    for files in ([], [".glyphh/glyphh/programs/commit/program.py"]):
        with pytest.raises(ContractRefused):
            ctx.git.check_files(files)
    (home / "a.py").write_text("a")
    (home / "b.py").write_text("b")
    git(home, "add", "b.py")
    with pytest.raises(ContractRefused) as refused:
        ctx.git.commit(["a.py"], "feat: a")
    assert "other files are staged (b.py)" in refused.value.message
    limited = ctx.lifecycle.git | {"commits": {"max_files": 1}}
    ctx._lifecycle = ctx.lifecycle.__class__(ctx.lifecycle.doc | {"git": limited})
    with pytest.raises(ContractRefused):
        ctx.git.check_files(["a.py", "b.py"])
    assert sorted(ctx.git.changed()) == ["a.py", "b.py"]


def test_permits_expire_and_are_used_once() -> None:
    assert not Permit("push", "p", "2000-01-01T00:00:00Z").live()
    assert not Permit("push", "p", "garbage").live()
    assert not Permit("push", "p", "2999-01-01T00:00:00Z", used=True).live()


def test_artifact_types_from_paths() -> None:
    assert artifact_types([".glyphh/artifacts/architecture.md", ".glyphh/artifacts/plan.json", "src/plan.json",
                           ".glyphh/artifacts/unknown.txt"]) == ["architecture", "plan"]


def test_a_pointer_repository_runs_glyphhs_programs_and_fetches_the_lifecycle(fake: FakeGlyphh, repo: Path,
                                                                              monkeypatch, capsys) -> None:
    install.init_pointer(repo, "demo", "acme", "acme/server", "web", server="https://glyphh.test")
    shown = {"lifecycle": "glyphh/adlc", "version": "1.0.0", "pin": "glyphh/adlc@1.0.0", "state": "active"}
    fake.on("GET", r"/v1/projects/demo/lifecycle$", lambda b: (200, shown))
    fake.on("POST", r"/lifecycle/steps/login$", lambda b: (200, {}))
    monkeypatch.chdir(repo)
    assert cli.main(["run", "start-step", "--step", "login", "--kind", "fix"], cwd=repo) == 0
    assert json.loads(capsys.readouterr().out) == {"branch": "fix/login"}
    assert fake.bodies("/permits$")[0]["repo"] == "web"


def test_a_pointer_repository_with_an_orgs_lifecycle(fake: FakeGlyphh, repo: Path) -> None:
    install.init_pointer(repo, "demo", "acme", "acme/server", "web", server="https://glyphh.test")
    adlc = json.loads((DEFAULTS / "lifecycles/adlc/lifecycle.json").read_text())
    shown = {"lifecycle": "acme/flow", "version": "2.0.0", "pin": "acme/flow@2.0.0"}
    fake.on("GET", r"/v1/projects/demo/lifecycle$", lambda b: (200, shown))
    flow = adlc | {"id": "acme/flow"}
    fake.on("GET", r"/v1/lifecycles/acme/flow/versions/2.0.0$", lambda b: (200, {"definition": flow}))
    assert context(fake, repo).lifecycle.doc["id"] == "acme/flow"
    fake.on("GET", r"/v1/lifecycles/acme/flow/versions/2.0.0$", lambda b: (200, {"definition": {"id": "bad"}}))
    with pytest.raises(ContractRefused):
        _ = context(fake, repo).lifecycle


def test_a_program_without_a_run_function(fake: FakeGlyphh, home: Path, capsys) -> None:
    program = Program(str(DEFAULTS / "programs" / "stage-advance" / "program.py"))
    assert program.main([], cwd=home) == 2
    assert "no @program.run" in capsys.readouterr().out
