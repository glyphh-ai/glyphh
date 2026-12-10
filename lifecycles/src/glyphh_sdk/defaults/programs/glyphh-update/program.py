# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh-sdk>=1.0,<2"]
# ///
"""Move `.glyphh/glyphh/` and the lock to this SDK's defaults, on a branch, by pull request."""

from glyphh_sdk import Program, install
from glyphh_sdk.naming import branch_name, commit_message

program = Program(__file__)


@program.run
def run(ctx) -> dict:
    branch = branch_name(ctx.lifecycle.git, "chore", "glyphh-update")
    ctx.git.start_branch(branch)
    with ctx.step("write"):
        changed = install.upgrade(ctx.project.root)
    if not changed:
        return {"changed": []}
    ctx.git.commit(changed, commit_message(ctx.lifecycle.git, "chore", "Update Glyphh's defaults"))
    ctx.git.push(branch)
    pr = ctx.glyphh.open_pull_request(branch=branch, summary="Update Glyphh's defaults")
    return {"changed": changed, "number": pr.number, "url": pr.url}
