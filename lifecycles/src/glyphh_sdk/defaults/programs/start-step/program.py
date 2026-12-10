# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh-sdk>=1.0,<2"]
# ///
"""Start a step's branch from the default branch, named as the lifecycle says, and mark the step doing."""

from glyphh_sdk import Program
from glyphh_sdk.naming import branch_name

program = Program(__file__)


@program.run
def run(ctx, step: str, kind: str = "feat", ticket: str | None = None) -> dict:
    branch = branch_name(ctx.lifecycle.git, kind, step, ticket)
    ctx.git.start_branch(branch)
    ctx.glyphh.start_step(step, branch)
    return {"branch": branch}
