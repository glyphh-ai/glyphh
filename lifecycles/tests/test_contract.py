"""A program's contract: fields, globs, the command line made from its inputs."""

import pytest

from glyphh_sdk import cli_args, contract
from glyphh_sdk.errors import ContractRefused

FIELDS = {
    "summary": {"type": "string", "max": 5, "pattern": "[a-z]+"},
    "count": {"type": "integer", "max": 3, "required": False},
    "files": {"type": "array", "items": "string", "required": False, "max": 2},
    "draft": {"type": "boolean", "required": False},
}


def test_good_fields_pass_and_nones_drop() -> None:
    got = contract.check_fields("inputs", FIELDS, {"summary": "abc", "count": 2, "files": ["a"], "draft": None})
    assert got == {"summary": "abc", "count": 2, "files": ["a"]}


@pytest.mark.parametrize(("given", "said"), [
    ({}, "summary: required"),
    ({"summary": 3}, "a string is wanted"),
    ({"summary": "abcdef"}, "at most 5"),
    ({"summary": "AB"}, "must match"),
    ({"summary": "a", "count": True}, "an integer is wanted"),
    ({"summary": "a", "count": 9}, "at most 3, not 9"),
    ({"summary": "a", "files": [1]}, "every item must be a string"),
    ({"summary": "a", "extra": 1}, "extra: not in the contract"),
])
def test_bad_fields_are_refused(given: dict, said: str) -> None:
    with pytest.raises(ContractRefused) as refused:
        contract.check_fields("inputs", FIELDS, given)
    assert said in refused.value.message


@pytest.mark.parametrize(("glob", "path", "hit"), [
    ("**", "a/b/c.py", True),
    (".glyphh/**", ".glyphh/glyphh/x.json", True),
    (".glyphh/**", "src/x.py", False),
    ("src/*.py", "src/a.py", True),
    ("src/*.py", "src/a/b.py", False),
    ("src/**/*.py", "src/a.py", True),
    ("src/**/*.py", "src/a/b/c.py", True),
    ("doc?.md", "doc1.md", True),
])
def test_globs(glob: str, path: str, hit: bool) -> None:
    assert bool(contract.glob_regex(glob).match(path)) is hit


DOC = {"id": "acme/x", "summary": "x", "inputs": FIELDS | {"ids": {"type": "array", "items": "integer"}}}


def test_command_line_from_inputs() -> None:
    got = cli_args.parse_inputs(DOC, ["--summary", "a", "--count", "2", "--files", "a", "--files", "b", "--no-draft",
                                      "--ids", "4"])
    assert got == {"summary": "a", "count": 2, "files": ["a", "b"], "draft": False, "ids": [4]}
    with pytest.raises(ContractRefused):
        cli_args.parse_inputs(DOC, ["--count", "many"])
