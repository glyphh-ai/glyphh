"""`ctx.glyphh`: what Glyphh does at a program's request, through its GitHub App and only with a permit.

Pull requests, merges and tags are Glyphh's (spec section 10), so the title, the required check and the tag are
always as the lifecycle says. Every path is under `/v1/projects/{slug}/lifecycle`.
"""

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from glyphh.context import Context


@dataclass(frozen=True)
class PullRequest:
    number: int
    url: str


class GlyphhApi:
    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx

    def _post(self, path: str, body: dict[str, Any], step: str | None = None) -> dict[str, Any]:
        with self.ctx.step(step or ""):
            return self.ctx.client.post(self.ctx.base + path, body)

    def stage(self) -> dict[str, Any]:
        """Where the project is: the stage, what it reads and writes, programs and git allowed, gates, approvals."""
        return self.ctx.client.get(self.ctx.base)

    def start_step(self, step: str, branch: str) -> dict[str, Any]:
        """Mark a stage's or plan step's run as started on its branch (the step goes `doing`)."""
        body = {"branch": branch, "repo": self.ctx.repo_name, "status": "doing"}
        return self._post(f"/steps/{step}", body, self.ctx.step_for("mark"))

    def artifact_files(self, kind: str) -> dict[str, str]:
        """The latest revision of an artifact type as its files in `.glyphh/artifacts/` (name → text)."""
        return self.ctx.client.get(f"{self.ctx.base}/artifacts/{kind}")["files"]

    def open_pull_request(self, branch: str, summary: str, body: str = "", ticket: str | None = None) -> PullRequest:
        permit = self.ctx.take("pull_request", branch=branch)
        sent = {"permit": permit.token, "repo": self.ctx.repo_name, "branch": branch, "summary": summary,
                "body": body, "ticket": ticket}
        answer = self._post("/pull_requests", sent, self.ctx.step_for("pull_request"))
        return PullRequest(number=answer["number"], url=answer["url"])

    def merge(self, number: int) -> dict[str, Any]:
        """Glyphh merges only with every gate passed; a refusal names what is missing."""
        permit = self.ctx.take("merge")
        sent = {"permit": permit.token, "repo": self.ctx.repo_name, "number": number}
        return self._post("/merges", sent, self.ctx.step_for("merge"))

    def release(self, version: str | None = None) -> dict[str, Any]:
        """Glyphh tags each repository in `git.order` and, on the same `tag` permit, opens the manifest's pull request
        in the home. Answers `{version, tags: {repo name: tag}, manifest_pull_request: <its url>}`, the pull
        request's `{number, url}` kept as `manifest`."""
        permit = self.ctx.take("tag")
        answer = self._post("/releases", {"permit": permit.token, "version": version}, self.ctx.step_for("tag"))
        pull = answer.get("manifest_pull_request")
        if isinstance(pull, dict):
            answer = answer | {"manifest": pull, "manifest_pull_request": pull.get("url")}
        return answer

    def start_stage_program(self, body: dict[str, Any]) -> dict[str, Any]:
        """Start a stage program run: `{program, version, hash, effective_hash, commits, only?}` (stage standards
        spec, section 12)."""
        return self.ctx.client.post(f"{self.ctx.base}/stage_programs", body)

    def stage_program_phase(self, run: str, body: dict[str, Any]) -> dict[str, Any]:
        """Send a phase's script outcomes `{phase, checks, detected?}`, or finish with `{finished: true,
        citations}`, which answers the decision, the failed rules worst first and the judges still to run."""
        return self.ctx.client.patch(f"{self.ctx.base}/stage_programs/{run}", body)

    def stage_program(self, run: str) -> dict[str, Any]:
        """A stage program run's record."""
        return self.ctx.client.get(f"{self.ctx.base}/stage_programs/{run}")

    def judge_brief(self, rule: str) -> dict[str, Any]:
        """The current run's brief for one rule's judge: all a judge may see."""
        return self.ctx.client.get(f"{self.ctx.base}/judges/{quote(rule, safe='')}")

    def judge_done(self, rule: str, output: dict[str, Any]) -> dict[str, Any]:
        """A judge's answer for its rule, its citations among it."""
        return self.ctx.client.post(f"{self.ctx.base}/judges/{quote(rule, safe='')}/done", {"output": output})

    def advance(self, commit: str) -> dict[str, Any]:
        """Gate the current run at a commit; every gate is answered, each with what it lacks."""
        return self._post("/advance", {"commit": commit, "repo": self.ctx.repo_name}, self.ctx.step_for("gate"))
