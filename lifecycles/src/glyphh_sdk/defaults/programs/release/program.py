# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh-sdk>=1.0,<2"]
# ///
"""Ask Glyphh to release: it tags each changed repository in `git.order` and opens the manifest's pull request."""

from glyphh_sdk import Program

program = Program(__file__)


@program.run
def run(ctx, version: str | None = None) -> dict:
    ctx.permit("tag")
    answer = ctx.glyphh.release(version)
    tags = [f"{name}={tag}" for name, tag in sorted(answer.get("tags", {}).items())]
    return {"version": answer["version"], "tags": tags, "manifest": answer.get("manifest_pull_request")}
