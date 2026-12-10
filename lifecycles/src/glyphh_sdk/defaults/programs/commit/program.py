# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh-sdk>=1.0,<2"]
# ///
"""Commit the named files on the step's branch, the message as the lifecycle says.

With `--artifacts plan`, the plan's latest revision is written to `.glyphh/artifacts/` from Glyphh and committed
with the rest, so the revision gains its commit when the push arrives.
"""

from glyphh_sdk import Program
from glyphh_sdk.naming import commit_message

program = Program(__file__)


def write_artifacts(ctx, kinds: list[str]) -> list[str]:
    written = []
    with ctx.step("artifacts"):
        for kind in kinds:
            for name, text in ctx.glyphh.artifact_files(kind).items():
                path = ctx.project.folder / "artifacts" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8", newline="\n")
                written.append(f".glyphh/artifacts/{name}")
    return written


@program.run
def run(ctx, message: str, files: list[str] | None = None, artifacts: list[str] | None = None,
        type: str = "feat", ticket: str | None = None) -> dict:
    paths = list(files or []) + write_artifacts(ctx, artifacts or [])
    if not paths:
        ctx.fail("name the files to commit (--files) or the artifacts to write (--artifacts)", reason="contract")
    sha = ctx.git.commit(paths, commit_message(ctx.lifecycle.git, type, message, ticket))
    return {"commit": sha, "files": paths}
