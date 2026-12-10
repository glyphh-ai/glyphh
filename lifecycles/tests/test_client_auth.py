"""The client's refusals, the device sign-in and where the token is kept."""

import io
import json
import os
import urllib.error
from pathlib import Path

import pytest
from conftest import FakeGlyphh

from glyphh_sdk import auth, client
from glyphh_sdk.errors import GlyphhError, PermitRefused, SignInNeeded


def test_refusals_by_status() -> None:
    raw = json.dumps({"error": {"code": "E_CONFLICT", "reason": "stage", "message": "In plan."}}).encode()
    refused = client.refusal(409, raw)
    assert isinstance(refused, PermitRefused) and refused.reason == "stage" and refused.message == "In plan."
    assert isinstance(client.refusal(401, b""), SignInNeeded)
    used = json.dumps({"error": {"code": "E_FORBIDDEN", "reason": "permit", "message": "No live permit."}}).encode()
    assert isinstance(client.refusal(403, used), PermitRefused)
    plain = client.refusal(403, json.dumps({"error": {"code": "E_FORBIDDEN", "message": "No."}}).encode())
    assert not isinstance(plain, PermitRefused) and plain.reason == "E_FORBIDDEN"
    other = client.refusal(500, b"not json")
    assert other.message == "Glyphh answered 500" and other.detail["status"] == 500


def test_network_failure_and_headers(fake: FakeGlyphh) -> None:
    def down(request, timeout):
        assert request.headers["Authorization"] == "Bearer t"
        raise urllib.error.URLError("refused")

    with pytest.raises(GlyphhError) as failed:
        client.Client("https://g.test/", "t", opener=down).get("/x")
    assert failed.value.reason == "network"
    assert client.Client("https://g.test", opener=lambda r, t: io.BytesIO(b"")).post("/x") == {}


def test_sign_in_polls_until_approved(fake: FakeGlyphh, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GLYPHH_TOKEN")
    start = {"device_code": "d", "user_code": "BCDF-GHJK", "verification_uri_complete": "https://g.test/v1/device?code=x",
             "interval": 1, "expires_in": 60}
    fake.on("POST", "/v1/device/code$", lambda b: (200, start))
    polls = iter([(400, {"error": {"code": "authorization_pending"}}), (400, {"error": {"code": "slow_down"}}),
                  (200, {"access_token": "secret", "install_id": "i"})])
    fake.on("POST", "/v1/device/token$", lambda b: next(polls))
    out, slept = io.StringIO(), []
    assert auth.sign_in(client.Client("https://g.test"), out, sleep=slept.append) == "secret"
    assert slept == [1, 1, 6] and "BCDF-GHJK" in out.getvalue() and "secret" not in out.getvalue()
    assert auth.token_for("https://g.test/") == "secret"
    assert fake.bodies("/device/code$")[0]["surface"] == "cli"
    if os.name == "posix":
        assert (auth.config_dir() / "credentials.json").stat().st_mode & 0o777 == 0o600


def test_sign_in_denied_or_expired(fake: FakeGlyphh) -> None:
    start = {"device_code": "d", "user_code": "u", "verification_uri_complete": "v", "interval": 1, "expires_in": 0}
    fake.on("POST", "/v1/device/code$", lambda b: (200, start))
    with pytest.raises(SignInNeeded):
        auth.sign_in(client.Client("https://g.test"), io.StringIO(), sleep=lambda s: None)
    fake.on("POST", "/v1/device/code$", lambda b: (200, start | {"expires_in": 60}))
    fake.on("POST", "/v1/device/token$", lambda b: (400, {"error": {"code": "access_denied", "message": "No."}}))
    with pytest.raises(GlyphhError) as denied:
        auth.sign_in(client.Client("https://g.test"), io.StringIO(), sleep=lambda s: None)
    assert denied.value.reason == "access_denied"


def test_token_needed(fake: FakeGlyphh, monkeypatch: pytest.MonkeyPatch) -> None:
    assert auth.token_for("https://x") == "test-token"
    monkeypatch.delenv("GLYPHH_TOKEN")
    with pytest.raises(SignInNeeded):
        auth.token_for("https://x")
    assert auth.machine_id() == auth.machine_id()


@pytest.mark.parametrize(("platform", "env", "tail"), [
    ("win32", {"APPDATA": "/appdata"}, ("appdata", "glyphh")),
    ("darwin", {}, ("Application Support", "glyphh")),
    ("linux", {"XDG_CONFIG_HOME": "/xdg"}, ("xdg", "glyphh")),
])
def test_config_dir_per_system(monkeypatch: pytest.MonkeyPatch, platform: str, env: dict, tail: tuple) -> None:
    monkeypatch.delenv("GLYPHH_CONFIG_DIR", raising=False)
    monkeypatch.setattr(auth.sys, "platform", platform)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert Path(auth.config_dir()).parts[-2:] == tail
