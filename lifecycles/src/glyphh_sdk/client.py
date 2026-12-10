"""Talking to Glyphh's server: JSON over HTTPS with the person's install token, standard library only.

Every refusal has the server's one shape, `{"error": {"code", "message", "reason"?, ...}}`; a `409 E_CONFLICT` is a
permit refused (`held`, `stage`, `program`, `branch`, `lock`) and keeps the server's message, which says what to run
instead.
"""

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from glyphh_sdk import __version__
from glyphh_sdk.errors import GlyphhError, PermitRefused, SignInNeeded

TIMEOUT = 30
Opener = Callable[[urllib.request.Request, float], Any]


def _urlopen(request: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 (the server is https or a test's)


class Client:
    def __init__(self, server: str, token: str | None = None, opener: Opener | None = None) -> None:
        self.server = server.rstrip("/")
        self.token = token
        self.opener = opener or _urlopen

    def get(self, path: str) -> dict[str, Any]:
        return self.send("GET", path)

    def post(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.send("POST", path, body or {})

    def patch(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self.send("PATCH", path, body)

    def send(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.server + path, data=data, method=method, headers=self._headers())
        try:
            with self.opener(request, TIMEOUT) as answer:
                raw = answer.read()
        except urllib.error.HTTPError as err:
            raise refusal(err.code, err.read()) from None
        except urllib.error.URLError as err:
            raise GlyphhError(f"cannot reach Glyphh at {self.server}: {err.reason}", reason="network") from None
        return json.loads(raw) if raw else {}

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json",
                   "User-Agent": f"glyphh-sdk/{__version__}"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers


def refusal(status: int, raw: bytes) -> GlyphhError:
    try:
        error = json.loads(raw).get("error", {})
    except (ValueError, AttributeError):
        error = {}
    message = error.get("message") or f"Glyphh answered {status}"
    if status == 401:
        return SignInNeeded(f"{message}. Sign in with `glyphh-sdk sign-in`.")
    if status == 409 or (status == 403 and error.get("reason") == "permit"):
        return PermitRefused(message, reason=error.get("reason", "permit"), detail=error)
    reason = error.get("reason") or error.get("code", "error")
    return GlyphhError(message, reason=reason, detail=error | {"status": status})
