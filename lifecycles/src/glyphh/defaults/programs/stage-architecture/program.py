# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh>=7.1,<8"]
# ///
"""Govern the architecture: every script check of its effective standard, phase by phase; Glyphh decides."""

from glyphh import Program
from glyphh.stage import govern

program = Program(__file__)


@program.run
def run(ctx, stage_run: str = "", only: list | None = None) -> dict:
    return govern(ctx, "architecture", only=only or None, stage_run=stage_run or None)
