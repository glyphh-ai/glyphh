"""A repository's binding: `.glyphh/project.json` found above the working directory (spec section 3).

The home holds the whole `.glyphh/`; every other repository holds only a `project.json` pointing home, and its
programs and lifecycle are Glyphh's defaults from this package or, for an org's own, fetched from Glyphh.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from glyphh_sdk import lifecycle as lifecycles
from glyphh_sdk import resources
from glyphh_sdk.errors import ContractRefused, NotGoverned

FOLDER = ".glyphh"


@dataclass(frozen=True)
class Project:
    root: Path
    doc: dict[str, Any]

    @property
    def folder(self) -> Path:
        return self.root / FOLDER

    @property
    def slug(self) -> str:
        return self.doc["project"]

    @property
    def server(self) -> str:
        return self.doc["server"].rstrip("/")

    @property
    def is_home(self) -> bool:
        return self.doc["home"] is True

    @property
    def pin(self) -> str:
        """`glyphh/adlc@1.0.0`; a pointer repository has none of its own (it follows its home's)."""
        return self.doc.get("lifecycle", "")

    def program_dirs(self, program: str) -> list[Path]:
        """Where a program is looked for, in order: the org's own, then Glyphh's in the repository, then the SDK's."""
        owner, _, name = program.rpartition("/")
        found = []
        if owner in ("", "glyphh"):
            found.append(self.folder / "glyphh" / "programs" / name)
        if owner != "glyphh":
            found.insert(0, self.folder / "programs" / name)
        if owner in ("", "glyphh") and not self.is_home:
            found.append(resources.defaults_root() / "programs" / name)
        return found

    def lifecycle_path(self) -> Path:
        if not self.pin:
            raise NotGoverned("this repository is not the project's home: its lifecycle is the home's", reason="home")
        owner, name = self.pin.split("@")[0].split("/")
        if owner == "glyphh":
            return self.folder / "glyphh" / "lifecycles" / name / "lifecycle.json"
        return self.folder / "lifecycles" / name / "lifecycle.json"

    def lifecycle(self) -> lifecycles.Lifecycle:
        path = self.lifecycle_path()
        if not path.is_file():
            raise NotGoverned(f"the pinned lifecycle {self.pin} is not at {path}", reason="lifecycle")
        found = lifecycles.load(path)
        if found.name != self.pin:
            raise ContractRefused(f"{path} is {found.name}, but project.json pins {self.pin}", reason="lifecycle")
        return found


def find_root(start: Path) -> Path:
    for folder in (start.resolve(), *start.resolve().parents):
        if (folder / FOLDER / "project.json").is_file():
            return folder
    raise NotGoverned(f"no {FOLDER}/project.json in {start} or above it: run `glyphh-sdk init` first")


def load(start: Path | None = None) -> Project:
    root = find_root(start or Path.cwd())
    path = root / FOLDER / "project.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    resources.check("project", doc)
    return Project(root=root, doc=doc)
