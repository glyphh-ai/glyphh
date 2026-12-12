# Changelog

## 7.1.0 (2026-12-11)

Stage programs (`docs/specs/stage-standards.md` in glyphh-ai/server, sections 4.3, 5 and 12).

- **`glyphh.stage`**: `govern(ctx, kind, only=None)` runs a stage's effective standard phase by phase (structure,
  completeness, references, arithmetic, graph, repository), sends each phase's script outcomes and the patterns
  detected, checks the judges' citations, and finishes the run. Every assert op of section 12 is computed
  in-process (`glyphh.stage.ops`); the expression evaluator is the server's, rule for rule.
- **Ten new default programs**, `glyphh/stage-<kind>` for requirements, architecture, components, prd, ux, plan,
  build, judge, approval and release, each writing nothing and making no git action.
- **The defaults are release 1.1.0**: the ADLC 1.1.0 on `glyphh/baseline@2`, with a UX stage of its own and each
  stage listing its stage program. `glyphh init` pins `glyphh/adlc@1.1.0`; release 1.0.0's hashes stay in
  `published.json`.
- `glyphh check <standard>#<check>` computes one script check over the project, as its stage program would.
- `ctx.glyphh` gains `start_stage_program`, `stage_program_phase`, `stage_program`, `judge_brief` and `judge_done`.
- `program.json` steps may be `script`, `human` or `judge`, and `standards` may name `glyphh/<layer>/<name>`; a
  lifecycle's `standards` gate may name `<org>/<id>`.

## 7.0.0 (2026-12-11)

`glyphh` on PyPI is now the lifecycle kit: the SDK Glyphh's lifecycle programs run on, Glyphh's default lifecycle
(`glyphh/adlc@1.0.0`) and programs, and their JSON Schemas. It was developed as `glyphh-sdk` 1.0.0, which was never
published.

- The distribution is `glyphh`, the import is `glyphh` (`from glyphh import Program`), and the command is `glyphh`
  (`init`, `upgrade`, `verify`, `check`, `hash`, `run`, `sign-in`).
- The default programs' PEP 723 headers depend on `glyphh>=7,<8`, so their hashes in `published.json` changed; the
  server carries the same files and hashes.
- **The Ada client is retired.** `glyphh` 6.2.0 and earlier were the client for Ada Cloud, which no longer runs.
  They stay on PyPI for anyone pinned to them, and are not developed further.
- **The rrotor client moved to `rrotor`.** The client and command for a rrotor you host yourself (what was
  `glyphh` 7.x in glyphh-ai/rrotor, never published) is `rrotor` on PyPI, from
  [glyphh-ai/rrotor](https://github.com/glyphh-ai/rrotor).
