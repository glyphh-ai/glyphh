"""Signing in as the person: the device sign-in the server has today (`/v1/device/code`, `/v1/device/token`).

The install's token is kept per server in the person's own config folder (mode 0600 where the system has modes),
or given in `GLYPHH_TOKEN`. It is never printed.
"""

import json
import os
import platform
import secrets
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TextIO

from glyphh_sdk import __version__
from glyphh_sdk.client import Client
from glyphh_sdk.errors import GlyphhError, SignInNeeded

PENDING = ("authorization_pending", "slow_down")


def config_dir() -> Path:
    if os.environ.get("GLYPHH_CONFIG_DIR"):
        return Path(os.environ["GLYPHH_CONFIG_DIR"])
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "glyphh"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "glyphh"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "glyphh"


def _path() -> Path:
    return config_dir() / "credentials.json"


def _saved() -> dict[str, Any]:
    path = _path()
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _save(saved: dict[str, Any]) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    if os.name == "posix":
        path.chmod(0o600)


def token_for(server: str) -> str:
    if os.environ.get("GLYPHH_TOKEN"):
        return os.environ["GLYPHH_TOKEN"]
    found = _saved().get("servers", {}).get(server.rstrip("/"), {}).get("token")
    if not found:
        raise SignInNeeded(f"not signed in to {server}: run `glyphh-sdk sign-in`")
    return found


def machine_id() -> str:
    saved = _saved()
    if not saved.get("machine_id"):
        saved["machine_id"] = secrets.token_urlsafe(24)
        _save(saved)
    return saved["machine_id"]


def sign_in(client: Client, out: TextIO, sleep: Callable[[float], None] = time.sleep) -> str:
    """Ask for a code, tell the person where to approve it, poll until the token comes."""
    start = client.post("/v1/device/code", {"machine_id": machine_id(), "name": platform.node()[:80] or "machine",
                                            "surface": "cli", "mod_version": f"glyphh-sdk {__version__}"})
    out.write(f"Open {start['verification_uri_complete']} and approve the code {start['user_code']}.\n")
    interval = start.get("interval", 5)
    deadline = time.monotonic() + start.get("expires_in", 600)
    while time.monotonic() < deadline:
        sleep(interval)
        try:
            answer = client.post("/v1/device/token", {"device_code": start["device_code"]})
        except GlyphhError as err:
            if err.reason not in PENDING:
                raise
            interval += 5 if err.reason == "slow_down" else 0
            continue
        _keep(client.server, answer)
        out.write("Signed in.\n")
        return answer["access_token"]
    raise SignInNeeded("the sign-in expired before it was approved: run `glyphh-sdk sign-in` again")


def _keep(server: str, answer: dict[str, Any]) -> None:
    saved = _saved()
    saved.setdefault("servers", {})[server] = {"token": answer["access_token"], "install_id": answer.get("install_id")}
    _save(saved)
