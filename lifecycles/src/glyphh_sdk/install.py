"""Writing a repository's `.glyphh/`: the home's whole layout, another repository's pointer, an upgrade of the defaults.

This writes files only; they reach the default branch by pull request (the `glyphh-init` and `glyphh-update`
programs), like every other change.
"""

import json
import shutil
from pathlib import Path
from typing import Any

from glyphh_sdk import lock, resources
from glyphh_sdk.errors import ContractRefused
from glyphh_sdk.project import FOLDER

DEFAULT_LIFECYCLE = "glyphh/adlc@1.0.0"
DEFAULT_SERVER = "https://api.glyphh.ai"


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def _refuse_existing(root: Path, force: bool) -> None:
    if (root / FOLDER / "project.json").exists() and not force:
        raise ContractRefused(f"{root / FOLDER / 'project.json'} exists: use `glyphh-sdk upgrade`, or --force",
                              reason="exists")


def copy_defaults(folder: Path) -> list[str]:
    """Replace `.glyphh/glyphh/` with this SDK's defaults and write their lock; the paths that changed."""
    target = folder / "glyphh"
    before = lock.hashes(target) if target.is_dir() else {}
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(resources.defaults_root(), target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    made = lock.make(target, lock.latest())
    lock.write(folder, made)
    after = made["files"]
    return sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))


def init_home(root: Path, project: str, org: str, repos: list[dict[str, str]], server: str = DEFAULT_SERVER,
              lifecycle: str = DEFAULT_LIFECYCLE, force: bool = False) -> list[str]:
    """The home's whole `.glyphh/`: the binding, Glyphh's defaults and their lock, the artifacts folder."""
    _refuse_existing(root, force)
    doc = {"project": project, "org": org, "server": server, "home": True, "lifecycle": lifecycle, "repos": repos}
    resources.check("project", doc)
    folder = root / FOLDER
    _write_json(folder / "project.json", doc)
    copy_defaults(folder)
    (folder / "artifacts").mkdir(exist_ok=True)
    return written(root)


def init_pointer(root: Path, project: str, org: str, home: str, name: str, server: str = DEFAULT_SERVER,
                 force: bool = False) -> list[str]:
    """Another repository of the project: only `project.json`, pointing home."""
    _refuse_existing(root, force)
    doc = {"project": project, "org": org, "server": server, "home": home, "name": name}
    resources.check("project", doc)
    _write_json(root / FOLDER / "project.json", doc)
    return written(root)


def upgrade(root: Path) -> list[str]:
    """Move the home's `.glyphh/glyphh/` and lock to this SDK's defaults; the paths that changed."""
    folder = root / FOLDER
    doc = json.loads((folder / "project.json").read_text(encoding="utf-8"))
    if doc.get("home") is not True:
        raise ContractRefused("only the home holds Glyphh's defaults; this repository points home", reason="home")
    changed = [f"{FOLDER}/{p}" for p in copy_defaults(folder)]
    return changed + [f"{FOLDER}/{lock.LOCK}"] if changed else []


def written(root: Path) -> list[str]:
    folder = root / FOLDER
    files = (p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return sorted(p.relative_to(root).as_posix() for p in files)
