"""`ctx.git`: the person's git, but only within the program's allowance.

Each action takes a permit first (asked for on the spot when the program has not asked), a commit holds only the
files named and only those the contract's `git.files.write` globs allow, nothing is ever committed or pushed on the
default branch, and `.glyphh/glyphh/` is written only by `glyphh-init` and `glyphh-update`.
"""

from collections.abc import Sequence
from pathlib import PurePosixPath

from glyphh_sdk.context import Context
from glyphh_sdk.errors import ContractRefused
from glyphh_sdk.gitrun import Git

DEFAULTS = ".glyphh/glyphh/"
MAY_WRITE_DEFAULTS = ("glyphh/glyphh-init", "glyphh/glyphh-update")
ARTIFACTS = {
    "requirements.md": "requirements", "architecture.md": "architecture", "architecture.json": "architecture",
    "components.json": "components", "prd.md": "prd", "plan.json": "plan", "ux.json": "ux",
    "design-system.json": "design-system", "blueprint.json": "blueprint",
}


def artifact_types(paths: Sequence[str]) -> list[str]:
    """The artifact types a set of paths writes (files in `.glyphh/artifacts/`)."""
    found = {ARTIFACTS.get(PurePosixPath(p).name) for p in paths if p.startswith(".glyphh/artifacts/")}
    return sorted(t for t in found if t)


class BoundGit:
    def __init__(self, ctx: Context, git: Git | None = None) -> None:
        self.ctx = ctx
        self.raw = git or Git(ctx.project.root)

    @property
    def default_branch(self) -> str:
        return self.ctx.lifecycle.git["default_branch"]

    def branch(self) -> str:
        return self.raw.branch()

    def head(self) -> str:
        return self.raw.head()

    def changed(self) -> list[str]:
        return self.raw.changed()

    def _remote_ref(self, branch: str) -> str:
        if self.raw.has_remote():
            self.raw.fetch("origin", branch)
            return f"origin/{branch}"
        return branch

    def start_branch(self, name: str) -> None:
        start = self.ctx.lifecycle.git.get("branches", {}).get("from", self.default_branch)
        self.ctx.take("branch", branch=name)
        with self.ctx.step(self.ctx.step_for("branch") or "branch"):
            self.raw.create_branch(name, self._remote_ref(start))

    def _not_default(self, verb: str) -> str:
        branch = self.raw.branch()
        if branch == self.default_branch:
            raise ContractRefused(f"nothing is {verb} on {branch}: start a step's branch first (start-step)",
                                  reason="branch")
        return branch

    def check_files(self, files: Sequence[str]) -> list[str]:
        paths = [PurePosixPath(f.replace("\\", "/")).as_posix() for f in files]
        if not paths:
            raise ContractRefused("name the files to commit", reason="contract")
        found = [p for p in paths if not self.ctx.contract.may_write(p)]
        if self.ctx.contract.id not in MAY_WRITE_DEFAULTS:
            found += [p for p in paths if p.startswith(DEFAULTS)]
        if found:
            raise ContractRefused(f"{self.ctx.contract.id} may not commit: {', '.join(sorted(set(found)))}",
                                  reason="contract")
        limit = self.ctx.lifecycle.git.get("commits", {}).get("max_files")
        if limit and len(paths) > limit:
            raise ContractRefused(f"{len(paths)} files in one commit; the lifecycle allows {limit}", reason="contract")
        return paths

    def commit(self, files: Sequence[str], message: str) -> str:
        branch = self._not_default("committed")
        paths = self.check_files(files)
        others = sorted(set(self.raw.staged()) - set(paths))
        if others:
            raise ContractRefused(f"other files are staged ({', '.join(others)}): unstage them or name them",
                                  reason="contract")
        self.ctx.take("commit", branch=branch, files=paths, artifacts=artifact_types(paths))
        with self.ctx.step(self.ctx.step_for("commit") or "commit"):
            self.raw.add(paths)
            return self.raw.commit(message)

    def push(self, branch: str | None = None) -> None:
        branch = branch or self._not_default("pushed")
        if branch == self.default_branch:
            raise ContractRefused(f"nothing is pushed to {branch}: it changes only by pull request", reason="branch")
        self.ctx.take("push", branch=branch)
        with self.ctx.step(self.ctx.step_for("push") or "push"):
            self.raw.push("origin", branch)

    def sync(self) -> str:
        """Merge the default branch into this one (a local merge commit, so a `commit` permit)."""
        branch = self._not_default("synced")
        self.ctx.take("commit", branch=branch)
        with self.ctx.step(self.ctx.step_for("merge") or "merge"):
            self.raw.merge(self._remote_ref(self.default_branch))
        return self.raw.head()
