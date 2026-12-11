# Changelog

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
