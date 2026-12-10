"""Glyphh's defaults: each valid, the ADLC as the spec's worked example, and the published record matching the files."""

import json

import pytest

from glyphh_sdk import contract, hashing, lifecycle, lock, resources

ROOT = resources.defaults_root()
PROGRAMS = ["glyphh-init", "start-step", "commit", "sync", "open-pr", "stage-advance", "merge", "release",
            "glyphh-update"]


def test_published_record_matches_the_packaged_files() -> None:
    assert lock.hashes(ROOT) == lock.published()[lock.latest()], "update published.json for a new release"


@pytest.mark.parametrize("name", PROGRAMS)
def test_each_default_program_is_valid_and_named_glyphh(name: str) -> None:
    found = contract.load(ROOT / "programs" / name)
    assert found.id == f"glyphh/{name}"
    text = (ROOT / "programs" / name / "program.py").read_text()
    assert text.startswith('# /// script\n# requires-python = ">=3.12"\n# dependencies = ["glyphh-sdk>=1.0,<2"]\n')
    assert "@program.run" in text


def test_every_program_folder_is_listed() -> None:
    assert sorted(p.name for p in (ROOT / "programs").iterdir() if p.is_dir()) == sorted(PROGRAMS)


def test_adlc_is_the_worked_example() -> None:
    adlc = lifecycle.load(ROOT / "lifecycles" / "adlc" / "lifecycle.json")
    assert adlc.name == "glyphh/adlc@1.0.0" and adlc.doc["baseline"] == "glyphh/baseline@1"
    order = [s["id"] for s in adlc.doc["stages"]]
    assert order == ["start", "requirements", "architecture", "components", "prd", "plan", "build", "judge",
                     "approval", "release"]
    assert adlc.stage("build")["programs"] == ["start-step", "commit", "sync", "open-pr"]
    assert adlc.stage("build")["repeat"] == "per_step"
    assert adlc.stage("approval")["git"] == ["merge"] and adlc.stage("release")["git"] == ["tag"]
    assert adlc.stage("judge")["programs"] == [] and adlc.stage("judge")["git"] == []
    assert adlc.stages_allowing("open-pr") == ["requirements", "architecture", "components", "prd", "plan", "build"]
    assert {"from": "approval", "to": "plan", "on": "return"} in adlc.doc["edges"]
    assert adlc.git["branches"] == {"pattern": "{kind}/{step}", "from": "main"}


def test_every_program_a_stage_names_exists() -> None:
    adlc = json.loads((ROOT / "lifecycles" / "adlc" / "lifecycle.json").read_text())
    named = {p for s in adlc["stages"] for p in s.get("programs", [])}
    assert named <= set(PROGRAMS)


def test_hash_helpers_agree() -> None:
    folder = ROOT / "programs" / "open-pr"
    doc = json.loads((folder / "program.json").read_text())
    assert hashing.program_dir_hash(folder) == hashing.program_hash(doc, (folder / "program.py").read_bytes())
    assert hashing.program_hash(doc, b"a\r\nb") == hashing.program_hash(doc, b"a\nb")
    assert hashing.lifecycle_hash({"b": 1, "a": "é"}) == hashing.digest('{"a":"é","b":1}'.encode())


def test_schemas_are_named_and_unknown_ones_refused() -> None:
    for name in resources.SCHEMAS:
        assert resources.schema(name)["$id"].endswith(f"{name}.schema.json")
    with pytest.raises(KeyError):
        resources.schema_path("nope")
