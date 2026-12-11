# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh>=7,<8"]
# ///
"""Push the step's branch and open its pull request through Glyphh, titled as the lifecycle says."""

from glyphh import Program
from glyphh.naming import branch_regex

program = Program(__file__)


@program.run
def run(ctx, summary: str, body: str = "") -> dict:
    ctx.permit("pull_request")
    branch = ctx.git.branch()
    found = branch_regex(ctx.lifecycle.git).match(branch)
    ticket = found.groupdict().get("ticket") if found else None
    ctx.git.push(branch)
    pr = ctx.glyphh.open_pull_request(branch=branch, summary=summary, body=body, ticket=ticket)
    return {"number": pr.number, "url": pr.url}
