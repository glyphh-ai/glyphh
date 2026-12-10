"""glyphh-sdk: the SDK Glyphh's lifecycle programs run on (docs/specs/lifecycles.md in glyphh-ai/server).

A program is `program.json` (its contract) and `program.py` (its code), run with `uv run`. The SDK reads
`.glyphh/`, refuses to run when a Glyphh default was edited, checks inputs and outputs, asks Glyphh for a permit
before every git action, runs git with argument lists only, and reports each step. Nothing in it decides a gate.
"""

__version__ = "1.0.0"

from glyphh_sdk.errors import GlyphhError  # noqa: E402
from glyphh_sdk.program import Program  # noqa: E402

__all__ = ["GlyphhError", "Program", "__version__"]
