# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh>=7.1,<8"]
# ///
"""Govern the components: every script check of their effective standard, phase by phase; Glyphh decides."""

from glyphh import Program
from glyphh.stage import govern

program = Program(__file__)


@program.run
def run(ctx, stage_run: str = "", only: list | None = None) -> dict:
    return govern(ctx, "components", only=only or None, stage_run=stage_run or None)
