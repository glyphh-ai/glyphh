# /// script
# requires-python = ">=3.12"
# dependencies = ["glyphh>=7,<8"]
# ///
"""Ask Glyphh to gate the current stage at the head commit; each gate comes back with what it lacks."""

from glyphh import Program

program = Program(__file__)


def said(gate: dict) -> str:
    line = f"{gate.get('gate', '?')}: {gate.get('outcome', '?')}"
    return f"{line} ({gate['detail']})" if gate.get("detail") else line


@program.run
def run(ctx) -> dict:
    answer = ctx.glyphh.advance(ctx.git.head())
    return {"stage": answer.get("stage", ""), "status": answer.get("status", ""),
            "gates": [said(g) for g in answer.get("gates", [])]}
