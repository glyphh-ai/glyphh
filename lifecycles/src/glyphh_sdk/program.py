"""`Program`: what a `program.py` is built on.

    program = Program(__file__)

    @program.run
    def run(ctx, summary: str, body: str = "") -> dict: ...

Run as a script (`uv run .glyphh/glyphh/programs/open-pr/program.py --summary "…"`), the decorated function runs at
once: the contract is read, Glyphh's defaults are checked against their published hashes (nothing runs on a
mismatch), the inputs are checked, the run is reported step by step, and the outputs are checked and printed as
JSON. A refusal prints `{"error": {"reason", "message"}}`, says the same on stderr, and exits 2.
"""

import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TextIO

from glyphh_sdk import auth, contract, hashing, lock, resources
from glyphh_sdk import project as projects
from glyphh_sdk.bounded import BoundGit
from glyphh_sdk.cli_args import parse_inputs
from glyphh_sdk.client import Client
from glyphh_sdk.context import Context
from glyphh_sdk.errors import GlyphhError
from glyphh_sdk.glyphh_api import GlyphhApi
from glyphh_sdk.report import Reporter

Run = Callable[..., dict[str, Any] | None]
UPDATE = "glyphh/glyphh-update"


class Program:
    def __init__(self, file: str, client: Client | None = None) -> None:
        self.folder = Path(file).resolve().parent
        self.client = client
        self.fn: Run | None = None

    def run(self, fn: Run) -> Run:
        self.fn = fn
        if fn.__module__ == "__main__":
            sys.exit(self.main(sys.argv[1:]))
        return fn

    def main(self, argv: Sequence[str], cwd: Path | None = None, out: TextIO | None = None,
             err: TextIO | None = None) -> int:
        out, err = out or sys.stdout, err or sys.stderr
        try:
            outputs = self.execute(argv, cwd or Path.cwd(), err)
        except GlyphhError as refused:
            out.write(json.dumps({"error": {"reason": refused.reason, "message": refused.message}}) + "\n")
            err.write(f"glyphh: refused ({refused.reason}): {refused.message}\n")
            return 2
        out.write(json.dumps(outputs) + "\n")
        return 0

    def execute(self, argv: Sequence[str], cwd: Path, err: TextIO) -> dict[str, Any]:
        found = contract.load(self.folder)
        inputs = contract.check_fields("inputs", found.doc["inputs"], parse_inputs(found.doc, argv))
        project = projects.load(cwd)
        self.verify(project, found.id)
        client = self.client or Client(project.server, auth.token_for(project.server))
        ctx = Context(project=project, contract=found, hash=hashing.program_dir_hash(self.folder), client=client)
        ctx.reporter = Reporter(client, ctx.base, err)
        ctx.git, ctx.glyphh = BoundGit(ctx), GlyphhApi(ctx)
        ctx.reporter.start({"program": found.id, "version": found.doc["version"], "hash": ctx.hash,
                            "inputs": inputs})
        try:
            outputs = contract.check_fields("outputs", found.doc["outputs"], (self.fn or _none)(ctx, **inputs) or {})
        except GlyphhError as refused:
            ctx.reporter.finish("failed", error=refused)
            raise
        ctx.reporter.finish("done", outputs)
        return outputs

    def verify(self, project: projects.Project, program: str) -> None:
        """Glyphh's defaults hash as published, or nothing runs. `glyphh-update`, run from this package, is what
        repairs them, so it alone runs over a broken lock."""
        packaged = resources.defaults_root()
        repairs = program == UPDATE and self.folder.is_relative_to(packaged)
        if project.is_home and (project.folder / "glyphh").is_dir() and not repairs:
            lock.verify(project.folder)
        if self.folder.is_relative_to(packaged):
            for name in ("program.json", "program.py"):
                rel = "glyphh/" + (self.folder / name).relative_to(packaged).as_posix()
                lock.verify_packaged(rel, self.folder / name)


def _none(ctx: Context, **_: Any) -> dict[str, Any]:
    raise GlyphhError("the program has no @program.run function", reason="program")
