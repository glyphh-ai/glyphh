"""`glyphh-sdk`: set up a repository's `.glyphh/`, check it, sign in, and run a program by its name.

    glyphh-sdk init --project glyphh --org glyphh-ai --name server        the home: the whole layout
    glyphh-sdk init --project glyphh --org glyphh-ai --home glyphh-ai/server --name platform   a pointer
    glyphh-sdk upgrade        Glyphh's defaults and the lock moved to this SDK's release
    glyphh-sdk verify         .glyphh/glyphh/ hashes as published (exit 1 with every problem)
    glyphh-sdk check lifecycle|program <path>      a lifecycle.json or program folder against its schema
    glyphh-sdk hash <path>    the hash Glyphh records for a lifecycle.json, a program folder or a file
    glyphh-sdk run <program> [--input …]           commit, open-pr, start-step, …
    glyphh-sdk sign-in
"""

import argparse
import json
import runpy
import sys
from collections.abc import Sequence
from pathlib import Path

from glyphh_sdk import auth, hashing, install, lock, resources
from glyphh_sdk import contract as contracts
from glyphh_sdk import lifecycle as lifecycles
from glyphh_sdk import project as projects
from glyphh_sdk.client import Client
from glyphh_sdk.errors import GlyphhError, NotGoverned
from glyphh_sdk.gitrun import Git


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="glyphh-sdk", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="write .glyphh/ for this repository")
    for flag in ("--project", "--org", "--name"):
        init.add_argument(flag, required=True)
    init.add_argument("--server", default=install.DEFAULT_SERVER)
    init.add_argument("--home", help="owner/repo of the project's home: this repository only points to it")
    init.add_argument("--repo", action="append", default=[], help="another repository, as name=owner/repo")
    init.add_argument("--lifecycle", default=install.DEFAULT_LIFECYCLE)
    init.add_argument("--force", action="store_true")
    sub.add_parser("upgrade", help="move .glyphh/glyphh/ and the lock to this SDK's defaults")
    sub.add_parser("verify", help="check .glyphh/glyphh/ against Glyphh's published hashes")
    check = sub.add_parser("check", help="check a lifecycle.json or a program folder")
    check.add_argument("kind", choices=["lifecycle", "program"])
    check.add_argument("path", type=Path)
    hashed = sub.add_parser("hash", help="the hash Glyphh records")
    hashed.add_argument("path", type=Path)
    run = sub.add_parser("run", help="run a program by its name", add_help=False)
    run.add_argument("program")
    run.add_argument("args", nargs=argparse.REMAINDER)
    sub.add_parser("sign-in", help="sign in to Glyphh as yourself")
    return parser


def cmd_init(args: argparse.Namespace, cwd: Path) -> list[str]:
    root = Git(cwd).run("rev-parse", "--show-toplevel")
    root_path = Path(root)
    if args.home:
        return install.init_pointer(root_path, args.project, args.org, args.home, args.name, args.server, args.force)
    git = Git(root_path)
    own = (git.repo() if git.has_remote() else None) or f"{args.org}/{root_path.name}"
    repos = [{"repo": own, "name": args.name}]
    for pair in args.repo:
        name, _, repo = pair.partition("=")
        repos.append({"repo": repo, "name": name})
    return install.init_home(root_path, args.project, args.org, repos, args.server, args.lifecycle, args.force)


def cmd_hash(path: Path) -> str:
    if path.is_dir():
        return hashing.program_dir_hash(path)
    if path.name == "lifecycle.json":
        return hashing.lifecycle_hash(json.loads(path.read_text(encoding="utf-8")))
    return hashing.file_hash(path)


def cmd_check(kind: str, path: Path) -> None:
    if kind == "program":
        contracts.load(path)
    else:
        lifecycles.load(path)


def cmd_run(program: str, argv: Sequence[str], cwd: Path) -> int:
    project = projects.load(cwd)
    places = project.program_dirs(program)
    if program.rpartition("/")[2] == "glyphh-update":
        places = [resources.defaults_root() / "programs" / "glyphh-update"]
    folder = next((d for d in places if (d / "program.py").is_file()), None)
    if folder is None:
        raise NotGoverned(f"no program {program!r} here; `glyphh-sdk upgrade` writes Glyphh's", reason="program")
    sys.argv = [str(folder / "program.py"), *argv]
    try:
        runpy.run_path(str(folder / "program.py"), run_name="__main__")
    except SystemExit as done:
        return int(done.code or 0)
    return 0


def main(argv: Sequence[str] | None = None, cwd: Path | None = None) -> int:
    args = _parser().parse_args(argv)
    here = cwd or Path.cwd()
    try:
        return _dispatch(args, here)
    except GlyphhError as err:
        sys.stderr.write(f"glyphh-sdk: {err.message}\n")
        return 1 if err.reason in ("lock", "schema", "lifecycle", "contract") else 2


def _dispatch(args: argparse.Namespace, here: Path) -> int:
    if args.command == "init":
        print("\n".join(cmd_init(args, here)))
    elif args.command == "upgrade":
        print("\n".join(install.upgrade(projects.find_root(here))) or "Glyphh's defaults are current.")
    elif args.command == "verify":
        lock.verify(projects.load(here).folder)
        print("Glyphh's defaults hash as published.")
    elif args.command == "check":
        cmd_check(args.kind, args.path)
        print(f"{args.path}: valid")
    elif args.command == "hash":
        print(cmd_hash(args.path))
    elif args.command == "run":
        return cmd_run(args.program, args.args, here)
    else:
        project_server = _server(here)
        auth.sign_in(Client(project_server), sys.stdout)
    return 0


def _server(here: Path) -> str:
    try:
        return projects.load(here).server
    except NotGoverned:
        return install.DEFAULT_SERVER
