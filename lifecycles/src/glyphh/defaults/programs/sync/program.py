# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh>=7,<8"]
# ///
"""Bring the step's branch up to date with the default branch (a merge, never a rebase onto it)."""

from glyphh import Program

program = Program(__file__)


@program.run
def run(ctx, push: bool = False) -> dict:
    head = ctx.git.sync()
    if push:
        ctx.git.push()
    return {"commit": head}
