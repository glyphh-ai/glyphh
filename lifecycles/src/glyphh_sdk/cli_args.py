"""A program's command line, made from its contract's `inputs`: `--summary "…"`, `--files a --files b`, `--draft`."""

import argparse
from collections.abc import Sequence
from typing import Any, NoReturn

from glyphh_sdk.errors import ContractRefused


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ContractRefused(f"{self.prog}: {message}", reason="contract")


def parser_for(doc: dict[str, Any]) -> argparse.ArgumentParser:
    parser = _Parser(prog=doc["id"], description=doc["summary"])
    for name, spec in doc["inputs"].items():
        flag, about = "--" + name.replace("_", "-"), spec.get("about", "")
        if spec["type"] == "boolean":
            parser.add_argument(flag, dest=name, action=argparse.BooleanOptionalAction, default=None, help=about)
        elif spec["type"] == "array":
            kind = int if spec["items"] == "integer" else str
            parser.add_argument(flag, dest=name, action="append", type=kind, default=None, help=about)
        else:
            kind = int if spec["type"] == "integer" else str
            parser.add_argument(flag, dest=name, type=kind, default=None, help=about)
    return parser


def parse_inputs(doc: dict[str, Any], argv: Sequence[str]) -> dict[str, Any]:
    return {k: v for k, v in vars(parser_for(doc).parse_args(list(argv))).items() if v is not None}
