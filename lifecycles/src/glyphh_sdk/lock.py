"""`.glyphh/glyphh.lock` and the hash check of Glyphh's defaults (spec section 3).

The authority is Glyphh's record of each published release's hashes, which this package carries in
`published.json`; the lock is a convenience, so editing the lock as well as a file changes nothing: both are
checked against the published record.
"""

import json
from functools import cache
from pathlib import Path

from glyphh_sdk import hashing, resources
from glyphh_sdk.errors import LockBroken

LOCK = "glyphh.lock"
PUBLISHED = resources.PACKAGE / "published.json"


@cache
def published() -> dict[str, dict[str, str]]:
    """Every release of Glyphh's defaults this SDK knows: release → {path under .glyphh/: hash}."""
    return json.loads(PUBLISHED.read_text(encoding="utf-8"))


def latest() -> str:
    return max(published(), key=lambda v: tuple(int(p) for p in v.split(".")))


def hashes(defaults: Path) -> dict[str, str]:
    """The hash of every file under a `glyphh/` folder, keyed `glyphh/<path>` with forward slashes."""
    files = sorted(p for p in defaults.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {"glyphh/" + p.relative_to(defaults).as_posix(): hashing.file_hash(p) for p in files}


def make(defaults: Path, release: str) -> dict:
    return {"glyphh": release, "files": hashes(defaults)}


def write(folder: Path, lock: dict) -> Path:
    path = folder / LOCK
    path.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read(folder: Path) -> dict:
    path = folder / LOCK
    if not path.is_file():
        raise LockBroken(f"{path} is missing: run `glyphh-sdk upgrade` to write Glyphh's defaults and their lock")
    lock = json.loads(path.read_text(encoding="utf-8"))
    resources.check("lock", lock)
    return lock


def problems(folder: Path) -> list[str]:
    """Every way `.glyphh/glyphh/` and the lock differ from the published release the lock names."""
    lock = read(folder)
    record = published().get(lock["glyphh"])
    if record is None:
        return [f"Glyphh defaults {lock['glyphh']} are newer than this SDK knows: upgrade glyphh-sdk"]
    actual = hashes(folder / "glyphh")
    found = [f"{p}: edited (it does not hash to Glyphh {lock['glyphh']})" for p in sorted(actual) if
             p in record and actual[p] != record[p]]
    found += [f"{p}: not one of Glyphh's files" for p in sorted(set(actual) - set(record))]
    found += [f"{p}: missing" for p in sorted(set(record) - set(actual))]
    if lock["files"] != record:
        found.append(f"{LOCK}: does not match Glyphh {lock['glyphh']}'s published hashes")
    return found


def verify(folder: Path) -> None:
    """Refuse to go on when a Glyphh default was edited: the program does not run."""
    found = problems(folder)
    if found:
        raise LockBroken(
            "Glyphh's defaults in .glyphh/glyphh/ are not as published, so nothing runs:\n  "
            + "\n  ".join(found)
            + "\nRestore them with `glyphh-sdk upgrade` (a pull request), never by hand.",
        )


def verify_packaged(rel: str, path: Path) -> None:
    """A default run from this package (a repository that is not the home) is checked the same way."""
    want = published()[latest()].get(rel)
    if want != hashing.file_hash(path):
        raise LockBroken(f"{rel} in glyphh-sdk does not hash to Glyphh {latest()}: reinstall glyphh-sdk")
