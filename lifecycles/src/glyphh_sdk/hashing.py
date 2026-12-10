"""The hashes Glyphh and the SDK agree on (spec section 6), so a file hashes the same on macOS, Linux and Windows.

- A file: SHA-256 of its bytes with every CRLF made LF (git's `autocrlf` on Windows must not change a hash).
- A lifecycle: SHA-256 of its canonical JSON (keys sorted, no spaces, UTF-8 unescaped), as design systems are.
- A program: SHA-256 of `program.json`'s canonical JSON, one LF, then `program.py`'s bytes with CRLF made LF.

Every hash is written `sha256:<64 hex>`.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

PREFIX = "sha256:"


def canonical(doc: Any) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def normalized(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def digest(data: bytes) -> str:
    return PREFIX + hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    return digest(normalized(path.read_bytes()))


def lifecycle_hash(doc: dict[str, Any]) -> str:
    return digest(canonical(doc))


def program_hash(contract: dict[str, Any], code: bytes) -> str:
    return digest(canonical(contract) + b"\n" + normalized(code))


def program_dir_hash(folder: Path) -> str:
    contract = json.loads((folder / "program.json").read_text(encoding="utf-8"))
    return program_hash(contract, (folder / "program.py").read_bytes())
