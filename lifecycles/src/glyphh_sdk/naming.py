"""Branch names and commit messages as a lifecycle's `git` strategy says (spec section 4)."""

import re
from typing import Any

from glyphh_sdk.errors import ContractRefused

KINDS = ("feat", "fix", "chore", "docs")
STEP = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
COMMIT_TYPES = ("feat", "fix", "chore", "docs", "refactor", "test", "build", "ci", "perf", "style", "revert")


def _kinds(git: dict[str, Any]) -> list[str]:
    return git.get("branches", {}).get("kinds") or list(KINDS)


def _ticket_pattern(git: dict[str, Any]) -> str:
    return git.get("tickets", {}).get("pattern") or "[A-Z][A-Z0-9]+-[0-9]+"


def branch_name(git: dict[str, Any], kind: str, step: str, ticket: str | None = None) -> str:
    """The branch for a stage or plan step, refused when a part breaks the strategy."""
    pattern = git.get("branches", {}).get("pattern", "{kind}/{step}")
    if kind not in _kinds(git):
        raise ContractRefused(f"branch kind {kind!r} is not one of {_kinds(git)}", reason="branch")
    if not STEP.match(step):
        raise ContractRefused(f"step {step!r} must be lower case letters, digits and dashes", reason="branch")
    needs_ticket = "{ticket}" in pattern and git.get("tickets", {}).get("required", False)
    if needs_ticket and not ticket:
        raise ContractRefused("this lifecycle needs a ticket key in the branch (--ticket)", reason="branch")
    if ticket and not re.fullmatch(_ticket_pattern(git), ticket):
        raise ContractRefused(f"ticket {ticket!r} does not match {_ticket_pattern(git)}", reason="branch")
    name = pattern.replace("{kind}", kind).replace("{step}", step).replace("{ticket}", ticket or "")
    return re.sub(r"/-|-{2,}", lambda m: m.group(0)[0], name).strip("-")


def branch_regex(git: dict[str, Any]) -> re.Pattern[str]:
    pattern = git.get("branches", {}).get("pattern", "{kind}/{step}")
    kinds = "|".join(map(re.escape, _kinds(git)))
    optional = "?" if not git.get("tickets", {}).get("required", False) else ""
    ticket = _ticket_pattern(git)
    table = {
        "{kind}": f"(?P<kind>{kinds})",
        "{step}": "(?P<step>[a-z0-9][a-z0-9-]*)",
        "{ticket}-": f"(?:(?P<ticket>{ticket})-){optional}",
        "{ticket}": f"(?P<ticket>{ticket}){optional}",
    }
    parts = re.split(r"(\{kind\}|\{step\}|\{ticket\}-|\{ticket\})", pattern)
    return re.compile("^" + "".join(table.get(p, re.escape(p)) for p in parts) + "$")


def branch_matches(git: dict[str, Any], branch: str) -> bool:
    return bool(branch_regex(git).match(branch))


def step_of(git: dict[str, Any], branch: str) -> str | None:
    found = branch_regex(git).match(branch)
    return found.group("step") if found and "step" in found.groupdict() else None


def commit_message(git: dict[str, Any], kind: str, summary: str, ticket: str | None = None) -> str:
    commits = git.get("commits", {})
    summary = summary.strip()
    if not summary:
        raise ContractRefused("a commit needs a summary", reason="commit")
    if commits.get("ticket") and not ticket:
        raise ContractRefused("this lifecycle needs the ticket key in every commit (--ticket)", reason="commit")
    said = f"{ticket} {summary}" if ticket and commits.get("ticket") else summary
    if commits.get("format", "conventional") == "conventional":
        if kind not in COMMIT_TYPES:
            raise ContractRefused(f"commit type {kind!r} is not one of {list(COMMIT_TYPES)}", reason="commit")
        return f"{kind}: {said}"
    return said
