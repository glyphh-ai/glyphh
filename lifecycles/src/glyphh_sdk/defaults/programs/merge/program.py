# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh-sdk>=1.0,<2"]
# ///
"""Ask Glyphh to merge a pull request; it merges only with every gate passed, by the lifecycle's method."""

from glyphh_sdk import Program

program = Program(__file__)


@program.run
def run(ctx, number: int) -> dict:
    ctx.permit("merge")
    answer = ctx.glyphh.merge(number)
    return {"merged": bool(answer.get("merged")), "commit": answer.get("sha"), "url": answer.get("url")}
