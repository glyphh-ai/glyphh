"""Writing `.glyphh/` and checking the defaults against the published record."""

import json
from pathlib import Path

import pytest

from glyphh_sdk import install, lock, project
from glyphh_sdk.errors import ContractRefused, LockBroken, NotGoverned

REPOS = [{"repo": "acme/demo", "name": "demo"}]


def test_home_layout(tmp_path: Path) -> None:
    files = install.init_home(tmp_path, "demo", "acme", REPOS)
    assert ".glyphh/project.json" in files and ".glyphh/glyphh.lock" in files
    assert ".glyphh/glyphh/lifecycles/adlc/lifecycle.json" in files
    assert ".glyphh/glyphh/programs/open-pr/program.py" in files
    assert (tmp_path / ".glyphh" / "artifacts").is_dir()
    (tmp_path / "sub").mkdir()
    found = project.load(tmp_path / "sub")
    assert found.is_home and found.pin == "glyphh/adlc@1.0.0" and found.server == "https://api.glyphh.ai"
    assert found.lifecycle().name == "glyphh/adlc@1.0.0"
    lock.verify(found.folder)


def test_pointer_layout(tmp_path: Path) -> None:
    assert install.init_pointer(tmp_path, "demo", "acme", "acme/server", "platform") == [".glyphh/project.json"]
    found = project.load(tmp_path)
    assert not found.is_home and found.doc["home"] == "acme/server"
    assert found.program_dirs("commit")[-1].parts[-3:] == ("defaults", "programs", "commit")
    with pytest.raises(NotGoverned):
        found.lifecycle()
    with pytest.raises(ContractRefused):
        install.upgrade(tmp_path)


def test_init_refuses_twice_and_bad_bindings(tmp_path: Path) -> None:
    install.init_pointer(tmp_path, "demo", "acme", "acme/server", "platform")
    with pytest.raises(ContractRefused):
        install.init_home(tmp_path, "demo", "acme", REPOS)
    install.init_home(tmp_path, "demo", "acme", REPOS, force=True)
    with pytest.raises(ContractRefused):
        install.init_pointer(tmp_path, "demo", "acme", "not a repo", "platform", force=True)


def test_no_binding(tmp_path: Path) -> None:
    with pytest.raises(NotGoverned):
        project.load(tmp_path)


def test_pinned_lifecycle_must_be_there_and_match(tmp_path: Path) -> None:
    install.init_home(tmp_path, "demo", "acme", REPOS, lifecycle="acme/flow@1.0.0")
    with pytest.raises(NotGoverned):
        project.load(tmp_path).lifecycle()
    own = tmp_path / ".glyphh" / "lifecycles" / "flow"
    own.mkdir(parents=True)
    adlc = json.loads((tmp_path / ".glyphh/glyphh/lifecycles/adlc/lifecycle.json").read_text())
    (own / "lifecycle.json").write_text(json.dumps(adlc))
    with pytest.raises(ContractRefused) as refused:
        project.load(tmp_path).lifecycle()
    assert "pins acme/flow@1.0.0" in refused.value.message
    assert project.load(tmp_path).program_dirs("acme/deploy") == [tmp_path / ".glyphh" / "programs" / "deploy"]


def test_every_kind_of_tampering_is_found(tmp_path: Path) -> None:
    install.init_home(tmp_path, "demo", "acme", REPOS)
    folder = tmp_path / ".glyphh"
    (folder / "glyphh" / "programs" / "sync" / "program.py").write_text("x")
    (folder / "glyphh" / "extra.txt").write_text("x")
    (folder / "glyphh" / "programs" / "merge" / "program.json").unlink()
    found = lock.problems(folder)
    assert "glyphh/programs/sync/program.py: edited (it does not hash to Glyphh 1.0.0)" in found
    assert "glyphh/extra.txt: not one of Glyphh's files" in found
    assert "glyphh/programs/merge/program.json: missing" in found
    with pytest.raises(LockBroken):
        lock.verify(folder)


def test_the_lock_is_not_the_authority(tmp_path: Path) -> None:
    install.init_home(tmp_path, "demo", "acme", REPOS)
    folder = tmp_path / ".glyphh"
    edited = folder / "glyphh" / "programs" / "sync" / "program.py"
    edited.write_text("x")
    lock.write(folder, lock.make(folder / "glyphh", "1.0.0"))
    assert any("sync/program.py: edited" in p for p in lock.problems(folder))
    lock.write(folder, {"glyphh": "9.0.0", "files": {}})
    assert lock.problems(folder) == ["Glyphh defaults 9.0.0 are newer than this SDK knows: upgrade glyphh-sdk"]
    (folder / "glyphh.lock").unlink()
    with pytest.raises(LockBroken):
        lock.read(folder)


def test_upgrade_restores_and_reports(tmp_path: Path) -> None:
    install.init_home(tmp_path, "demo", "acme", REPOS)
    assert install.upgrade(tmp_path) == []
    (tmp_path / ".glyphh/glyphh/programs/sync/program.py").write_text("x")
    assert install.upgrade(tmp_path) == [".glyphh/glyphh/programs/sync/program.py", ".glyphh/glyphh.lock"]
    assert lock.problems(tmp_path / ".glyphh") == []


def test_a_packaged_default_is_checked_too(tmp_path: Path) -> None:
    bad = tmp_path / "program.py"
    bad.write_text("x")
    with pytest.raises(LockBroken):
        lock.verify_packaged("glyphh/programs/sync/program.py", bad)
