"""Reporting a program's run to Glyphh (`program_runs`), step by step, so the platform draws it as it goes.

Reporting never stops a program: a report Glyphh does not take is written to stderr and the work goes on. What
stops a program is a permit refused.
"""

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, TextIO

from glyphh_sdk.client import Client
from glyphh_sdk.errors import GlyphhError


class Reporter:
    def __init__(self, client: Client | None, base: str, err: TextIO = sys.stderr) -> None:
        self.client = client
        self.base = base
        self.err = err
        self.run_id: str | None = None
        self.steps: list[dict[str, Any]] = []

    def start(self, body: dict[str, Any]) -> None:
        answer = self._send("POST", f"{self.base}/program_runs", body)
        self.run_id = answer.get("id") if answer else None

    def step(self, step: str, status: str, detail: str = "") -> None:
        self.steps.append({"step": step, "status": status, "detail": detail})
        self._update({"step": step, "status": status, "detail": detail[:2000]})

    def finish(self, status: str, outputs: dict[str, Any] | None = None, error: GlyphhError | None = None) -> None:
        body: dict[str, Any] = {"status": status, "outputs": outputs or {}}
        if error is not None:
            body["error"] = {"reason": error.reason, "message": error.message[:2000]}
        self._update(body)

    @contextmanager
    def around(self, step: str | None) -> Iterator[None]:
        if step is None:
            yield
            return
        self.step(step, "running")
        try:
            yield
        except GlyphhError as err:
            self.step(step, "failed", err.message)
            raise
        self.step(step, "done")

    def _update(self, body: dict[str, Any]) -> None:
        if self.run_id:
            self._send("PATCH", f"{self.base}/program_runs/{self.run_id}", body)

    def _send(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any] | None:
        if self.client is None:
            return None
        try:
            return self.client.send(method, path, body)
        except GlyphhError as err:
            self.err.write(f"glyphh-sdk: the run's report was not taken ({err.message})\n")
            return None
