"""What a program's `run` is handed: the project, its lifecycle, permits, the bounded git, Glyphh's calls, reporting.

A permit is one action for five minutes (spec section 11). The SDK refuses an action the program's own contract
does not list before Glyphh is asked; Glyphh refuses the rest (`held`, `stage`, `program`, `branch`, `lock`).
"""

from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from glyphh_sdk import lifecycle as lifecycles
from glyphh_sdk import resources
from glyphh_sdk.client import Client
from glyphh_sdk.contract import Contract
from glyphh_sdk.errors import ContractRefused, GlyphhError
from glyphh_sdk.gitrun import Git
from glyphh_sdk.project import Project
from glyphh_sdk.report import Reporter


@dataclass
class Permit:
    action: str
    token: str
    expires_at: str
    used: bool = False

    def live(self) -> bool:
        try:
            ends = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
        except ValueError:
            return False
        return not self.used and ends > datetime.now(UTC)


@dataclass
class Context:
    project: Project
    contract: Contract
    hash: str
    client: Client
    git: Any = None
    glyphh: Any = None
    reporter: Reporter | None = None
    permits: list[Permit] = field(default_factory=list)
    _lifecycle: lifecycles.Lifecycle | None = None

    @property
    def base(self) -> str:
        return f"/v1/projects/{self.project.slug}/lifecycle"

    @property
    def repo_name(self) -> str:
        if not self.project.is_home:
            return self.project.doc["name"]
        repo = Git(self.project.root).repo() if Git(self.project.root).has_remote() else None
        listed = {r["repo"]: r["name"] for r in self.project.doc["repos"]}
        return listed.get(repo or "", self.project.doc["repos"][0]["name"])

    @property
    def lifecycle(self) -> lifecycles.Lifecycle:
        if self._lifecycle is None:
            self._lifecycle = self.project.lifecycle() if self.project.is_home else self._fetched_lifecycle()
        return self._lifecycle

    def _fetched_lifecycle(self) -> lifecycles.Lifecycle:
        """A repository that is not the home follows the home's pin, which Glyphh holds."""
        pin = self.client.get(self.base)["pin"]  # `name@version`; `lifecycle` is the name alone
        name, version = pin.split("@")
        owner, short = name.split("/")
        if owner == "glyphh":
            return lifecycles.load(resources.defaults_root() / "lifecycles" / short / "lifecycle.json")
        doc = self.client.get(f"/v1/lifecycles/{owner}/{short}/versions/{version}")["definition"]
        found = lifecycles.problems(doc)
        if found:
            raise ContractRefused(f"{pin} from Glyphh is not valid:\n  " + "\n  ".join(found), reason="lifecycle")
        return lifecycles.Lifecycle(doc)

    def step_for(self, action: str) -> str | None:
        """The contract step that does an action, so it is reported as it runs."""
        for step in self.contract.doc["steps"]:
            if step.get("action") == action or step["id"] == action:
                return step["id"]
        return None

    def permit(self, action: str, branch: str | None = None, **extra: Any) -> Permit:
        """Ask Glyphh whether the current stage allows `action`; refused here first if the contract does not."""
        if action not in self.contract.actions:
            raise ContractRefused(
                f"{self.contract.id} asked to {action}, which its program.json does not allow "
                f"(it allows {self.contract.actions or 'no git action'})", reason="contract")
        git = Git(self.project.root)
        body = {"program": self.contract.id, "version": self.contract.doc["version"], "hash": self.hash,
                "action": action, "branch": branch or git.branch(), "commit": git.head(),
                "repo": self.repo_name, **extra}
        with self._around("permit"):
            answer = self.client.post(f"{self.base}/permits", body)
        held = Permit(action=action, token=answer["permit"], expires_at=answer["expires_at"])
        self.permits.append(held)
        return held

    def take(self, action: str, branch: str | None = None, **extra: Any) -> Permit:
        """A live permit for one action, asked for now if none is held; it is used up."""
        held = next((p for p in self.permits if p.action == action and p.live()), None)
        held = held or self.permit(action, branch, **extra)
        held.used = True
        return held

    def _around(self, step: str | None):
        if self.reporter is None:
            return nullcontext()
        return self.reporter.around(step if step in {s["id"] for s in self.contract.doc["steps"]} else None)

    def step(self, step: str):
        """`with ctx.step("tests"):` reports a step of the contract by its id as it runs."""
        return self._around(step)

    def fail(self, message: str, reason: str = "program") -> None:
        raise GlyphhError(message, reason=reason)
