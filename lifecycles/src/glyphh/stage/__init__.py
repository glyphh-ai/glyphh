"""Stage programs (docs/specs/stage-standards.md in glyphh-ai/server, sections 4.3, 5 and 12): the kit computes
every `script` check of a stage's effective standard over the artifact bundle and the repository, phase by phase,
and sends each outcome to Glyphh, which computes the rules' results and the decision. No check here is learned or
statistical: each is a plain computation over what is written."""

from glyphh.stage.engine import govern, one

__all__ = ["govern", "one"]
