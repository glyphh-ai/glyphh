# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh-sdk>=1.0,<2"]
# ///
"""Commit the `.glyphh/` that `glyphh-sdk init` wrote, on its own branch, and open its pull request."""

from glyphh_sdk import Program
from glyphh_sdk.naming import branch_name, commit_message

program = Program(__file__)


@program.run
def run(ctx, summary: str = "Set up Glyphh") -> dict:
    files = [p for p in ctx.git.changed() if p.startswith(".glyphh/")]
    if not files:
        ctx.fail("nothing in .glyphh/ to commit: run `glyphh-sdk init` first", reason="contract")
    branch = branch_name(ctx.lifecycle.git, "chore", "glyphh-init")
    ctx.git.start_branch(branch)
    ctx.git.commit(files, commit_message(ctx.lifecycle.git, "chore", summary))
    ctx.git.push(branch)
    pr = ctx.glyphh.open_pull_request(branch=branch, summary=summary)
    return {"branch": branch, "number": pr.number, "url": pr.url}
