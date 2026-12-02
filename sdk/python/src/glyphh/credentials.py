"""What `glyphh login` keeps for this machine: the API key and, beside it, the address where Ada answers.
~/.glyphh/credentials.json, mode 0600 from its first byte, written to a temporary name and renamed into place, so no
reader ever sees half a file. `Ada()` reads the key when none is given and GLYPHH_API_KEY is not set, and the address
when none is given and GLYPHH_ADA_URL is not set."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

#: What every Ada API key starts with.
KEY_PREFIX = "glyphh_ak_"


def credentials_path(home: Optional[Path] = None) -> Path:
    return (home or Path.home()) / ".glyphh" / "credentials.json"


def _kept(path: Optional[Path], name: str) -> Optional[str]:
    try:
        v = json.loads((path or credentials_path()).read_text("utf-8"))
    except (OSError, ValueError):
        return None
    found = v.get(name) if isinstance(v, dict) else None
    return found if isinstance(found, str) and found else None


def read_key(path: Optional[Path] = None) -> Optional[str]:
    """The kept API key; None when there is none."""
    return _kept(path, "api_key")


def read_url(path: Optional[Path] = None) -> Optional[str]:
    """The address kept beside the key (`glyphh login --url ...`); None when there is none."""
    return _kept(path, "url")


def save_key(key: str, path: Optional[Path] = None, *, url: Optional[str] = None) -> Path:
    """Keeps the key and, when given, the address where Ada answers beside it."""
    path = path or credentials_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.unlink(missing_ok=True)
    kept: Dict[str, Any] = {"api_key": key}
    if url:
        kept["url"] = url.rstrip("/")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(kept, indent=2) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return path


def forget_key(path: Optional[Path] = None) -> bool:
    """Forgets the kept key and address here; False when there were none. The key itself stays live until revoked."""
    try:
        (path or credentials_path()).unlink()
    except FileNotFoundError:
        return False
    return True
