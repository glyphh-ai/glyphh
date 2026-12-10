"""The lifecycle's schema and graph rules, and branch and commit naming."""

import copy
import json

import pytest

from glyphh_sdk import lifecycle, naming, resources
from glyphh_sdk.errors import ContractRefused

ADLC = json.loads((resources.defaults_root() / "lifecycles" / "adlc" / "lifecycle.json").read_text())


def changed(fn) -> list[str]:
    doc = copy.deepcopy(ADLC)
    fn(doc)
    return lifecycle.problems(doc)


def test_the_adlc_has_no_problems() -> None:
    assert lifecycle.problems(ADLC) == []


def test_schema_problems_come_first() -> None:
    found = changed(lambda d: d["stages"][0].update(kind="nonsense"))
    assert found and found[0].startswith("stages/0/kind")


def test_graph_rules() -> None:
    assert "stage 'start' is named twice" in changed(lambda d: d["stages"].append(dict(d["stages"][0])))
    assert any("exactly one stage of kind start" in p for p in changed(lambda d: d.update(start="build")))
    assert any("no stage 'ghost'" in p for p in changed(lambda d: d["edges"].append({"from": "ghost", "to": "build"})))
    orphan = {"id": "orphan", "kind": "custom"}
    found = changed(lambda d: d["stages"].append(orphan))
    assert "stage 'orphan' cannot be reached from 'start'" in found
    assert "stage 'orphan' has no path to a release" in found
    forward_fail = {"from": "plan", "to": "release", "on": "fail"}
    assert any("does not point backwards" in p for p in changed(lambda d: d["edges"].append(forward_fail)))


def test_external_stages_need_their_contract() -> None:
    stage = {"id": "provision", "kind": "external"}
    assert changed(lambda d: d["stages"].append(stage))[0].startswith("stages/10")


def test_load_refuses_a_bad_file(tmp_path) -> None:
    path = tmp_path / "lifecycle.json"
    path.write_text(json.dumps({"id": "x"}))
    with pytest.raises(ContractRefused) as refused:
        lifecycle.load(path)
    assert refused.value.reason == "lifecycle"
    with pytest.raises(KeyError):
        lifecycle.Lifecycle(ADLC).stage("ghost")


TICKETED = {"default_branch": "main", "branches": {"pattern": "{kind}/{ticket}-{step}", "kinds": ["feat", "fix"]},
            "tickets": {"required": True, "pattern": "[A-Z][A-Z0-9]+-[0-9]+"}, "commits": {"ticket": True}}


def test_branch_names() -> None:
    assert naming.branch_name(ADLC["git"], "feat", "api-keys") == "feat/api-keys"
    assert naming.branch_name(TICKETED, "fix", "login", "GLY-12") == "fix/GLY-12-login"
    for bad in (("chore", "x", "GLY-1"), ("feat", "Bad Step", "GLY-1"), ("feat", "x", None), ("feat", "x", "nope")):
        with pytest.raises(ContractRefused):
            naming.branch_name(TICKETED, *bad)


def test_branch_matching() -> None:
    assert naming.branch_matches(ADLC["git"], "docs/plan")
    assert not naming.branch_matches(ADLC["git"], "main")
    assert naming.branch_matches(TICKETED, "feat/GLY-3-login")
    assert not naming.branch_matches(TICKETED, "feat/login")
    assert naming.step_of(TICKETED, "feat/GLY-3-login") == "login"
    assert naming.step_of(ADLC["git"], "main") is None
    optional = {**TICKETED, "tickets": {"required": False}}
    assert naming.branch_matches(optional, "feat/login") and naming.branch_matches(optional, "feat/AB-1-login")
    trailing = {"branches": {"pattern": "{step}-{ticket}"}, "tickets": {"required": True}}
    assert naming.branch_regex(trailing).match("login-AB-2").group("ticket") == "AB-2"


def test_commit_messages() -> None:
    assert naming.commit_message(ADLC["git"], "fix", " the bug ") == "fix: the bug"
    assert naming.commit_message(TICKETED, "feat", "keys", "GLY-1") == "feat: GLY-1 keys"
    assert naming.commit_message({"commits": {"format": "plain"}}, "anything", "keys") == "keys"
    for bad in ((ADLC["git"], "feat", " "), (TICKETED, "feat", "keys"), (ADLC["git"], "nope", "keys")):
        with pytest.raises(ContractRefused):
            naming.commit_message(*bad)
