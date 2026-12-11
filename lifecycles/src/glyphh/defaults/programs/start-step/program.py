# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh>=7,<8"]
# ///
"""Start a step's branch from the default branch, named as the lifecycle says, and mark the step doing."""

from glyphh import Program
from glyphh.naming import branch_name

program = Program(__file__)


@program.run
def run(ctx, step: str, kind: str = "feat", ticket: str | None = None) -> dict:
    branch = branch_name(ctx.lifecycle.git, kind, step, ticket)
    ctx.git.start_branch(branch)
    ctx.glyphh.start_step(step, branch)
    return {"branch": branch}
