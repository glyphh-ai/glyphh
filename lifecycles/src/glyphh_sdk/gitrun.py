"""The person's own git, run with argument lists (never a shell), so commits are theirs and their credentials push.

This is plain git; what a program may do with it is bounded by `context.BoundGit`.
"""

import re
import subprocess
from collections.abc import Sequence
from pathlib import Path

from glyphh_sdk.errors import GitFailed

REMOTE = re.compile(r"github\.com[:/](?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$")


class Git:
    def __init__(self, root: Path, binary: str = "git") -> None:
        self.root = root
        self.binary = binary

    def run(self, *args: str) -> str:
        done = subprocess.run(  # noqa: S603 (an argument list, no shell)
            [self.binary, *args], cwd=self.root, capture_output=True, text=True, check=False,
        )
        if done.returncode != 0:
            said = (done.stderr or done.stdout).strip()
            raise GitFailed(f"git {' '.join(args)} failed: {said}")
        return done.stdout.strip()

    def branch(self) -> str:
        return self.run("rev-parse", "--abbrev-ref", "HEAD")

    def head(self) -> str:
        return self.run("rev-parse", "HEAD")

    def changed(self) -> list[str]:
        """Every path with a change, staged or not, untracked included, with forward slashes."""
        out = self.run("status", "--porcelain=v1", "-z", "--untracked-files=all")
        paths = []
        entries = iter(out.split("\0"))
        for entry in entries:
            if not entry:
                continue
            paths.append(entry[3:])
            if entry[0] in "RC":
                next(entries, None)
        return paths

    def staged(self) -> list[str]:
        out = self.run("diff", "--cached", "--name-only", "-z")
        return [p for p in out.split("\0") if p]

    def add(self, paths: Sequence[str]) -> None:
        self.run("add", "--", *paths)

    def commit(self, message: str) -> str:
        self.run("commit", "-m", message)
        return self.head()

    def create_branch(self, name: str, start: str) -> None:
        self.run("switch", "-c", name, start)

    def fetch(self, remote: str, ref: str) -> None:
        self.run("fetch", remote, ref)

    def merge(self, ref: str) -> None:
        self.run("merge", "--no-edit", ref)

    def push(self, remote: str, branch: str) -> None:
        self.run("push", "--set-upstream", remote, branch)

    def has_remote(self, remote: str = "origin") -> bool:
        return remote in self.run("remote").split()

    def repo(self, remote: str = "origin") -> str | None:
        """`owner/name` of a GitHub remote, else None."""
        found = REMOTE.search(self.run("remote", "get-url", remote))
        return found.group("repo") if found else None
