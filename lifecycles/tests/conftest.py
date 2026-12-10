"""Fixtures: a real git repository with a local `origin`, and a fake Glyphh answering the SDK's calls in-process."""

import io
import json
import re
import subprocess
import urllib.error
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from glyphh_sdk import client, install

Answer = tuple[int, dict[str, Any]]


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)
    return done.stdout.strip()


class FakeGlyphh:
    """Answers by (method, path regex); records every call. Permits are yes unless a test says otherwise."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.routes: list[tuple[str, re.Pattern[str], Callable[[dict[str, Any]], Answer]]] = []
        later = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
        permit = lambda b: (200, {"permit": f"permit-{b['action']}", "expires_at": later})  # noqa: E731
        self.on("POST", r"/lifecycle/permits$", permit)
        self.on("POST", r"/lifecycle/program_runs$", lambda b: (200, {"id": "run-1"}))
        self.on("PATCH", r"/lifecycle/program_runs/", lambda b: (200, {}))

    def on(self, method: str, pattern: str, answer: Callable[[dict[str, Any]], Answer]) -> None:
        self.routes.insert(0, (method, re.compile(pattern), answer))

    def paths(self, method: str | None = None) -> list[str]:
        return [p for m, p, _ in self.calls if method in (None, m)]

    def bodies(self, pattern: str) -> list[dict[str, Any]]:
        return [b for _, p, b in self.calls if re.search(pattern, p)]

    def __call__(self, request: Any, timeout: float) -> Any:
        path = request.full_url.split("://", 1)[1].split("/", 1)[1]
        body = json.loads(request.data) if request.data else {}
        self.calls.append((request.get_method(), "/" + path, body))
        for method, pattern, answer in self.routes:
            if method == request.get_method() and pattern.search("/" + path):
                status, doc = answer(body)
                raw = json.dumps(doc).encode()
                if status >= 400:
                    raise urllib.error.HTTPError(request.full_url, status, "no", {}, io.BytesIO(raw))
                return io.BytesIO(raw)
        raise urllib.error.HTTPError(request.full_url, 404, "no", {}, io.BytesIO(b'{"error": {"code": "E_NOT_FOUND"}}'))


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeGlyphh:
    found = FakeGlyphh()
    monkeypatch.setattr(client, "_urlopen", found)
    monkeypatch.setenv("GLYPHH_TOKEN", "test-token")
    monkeypatch.setenv("GLYPHH_CONFIG_DIR", str(tmp_path / "config"))
    return found


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    origin, root = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for key, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false")):
        git(root, "config", key, value)
    (root / "README.md").write_text("hello\n")
    git(root, "add", "README.md")
    git(root, "commit", "-q", "-m", "first")
    git(root, "remote", "add", "origin", str(origin))
    git(root, "push", "-q", "-u", "origin", "main")
    return root


@pytest.fixture
def home(repo: Path) -> Path:
    """A home repository whose `.glyphh/` is on main already (as after the glyphh-init pull request merged)."""
    install.init_home(repo, "demo", "acme", [{"repo": "acme/demo", "name": "demo"}], server="https://glyphh.test")
    git(repo, "add", ".glyphh")
    git(repo, "commit", "-q", "-m", "chore: set up Glyphh")
    git(repo, "push", "-q", "origin", "main")
    return repo
