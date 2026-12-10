"""Every refusal the SDK raises: one `reason` word and a message that says what to do instead."""


class GlyphhError(Exception):
    """A refusal. `reason` is one word, as the server's `409 E_CONFLICT` reasons are."""

    reason = "error"

    def __init__(self, message: str, reason: str | None = None, detail: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        if reason:
            self.reason = reason
        self.detail = detail or {}


class NotGoverned(GlyphhError):
    """No `.glyphh/project.json` above the working directory."""

    reason = "project"


class LockBroken(GlyphhError):
    """A Glyphh default does not hash to its published version: it was edited."""

    reason = "lock"


class ContractRefused(GlyphhError):
    """The program asked for more than its own `program.json` allows, or its inputs or outputs are wrong."""

    reason = "contract"


class PermitRefused(GlyphhError):
    """Glyphh said no to a git action (`held`, `stage`, `program`, `branch`, `lock`)."""

    reason = "permit"


class SignInNeeded(GlyphhError):
    """No token for the server: the person signs in first."""

    reason = "sign_in"


class GitFailed(GlyphhError):
    """A git command failed; the message carries what git said."""

    reason = "git"
