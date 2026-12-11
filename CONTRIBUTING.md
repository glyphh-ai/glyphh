# Contributing

Thank you for helping. This repository takes changes **only by pull request**.

## What is here

Two things:

- **The Glyphh plugin for Claude Code** (`plugins/glyphh`, and the marketplace in `.claude-plugin/`): Glyphh's
  architecture product. A person tells Claude what they want to build and gets an architecture back, kept as a
  project on the Glyphh platform. The plugin holds the Glyphh connector (`https://api.glyphh.ai/mcp`), the skill
  that works it, and the reference architecture it designs from.
- **The Ada kernel and its benchmarks** (`kernel/`, `benchmarks/`, `demos/`), kept here because
  [rrotor](https://github.com/glyphh-ai/rrotor) builds on the kernel: it installs `kernel/` from this repository
  at a pinned commit. A change to `kernel/` reaches rrotor only when rrotor moves its pin.

`server/` and `platform/` are a snapshot of the Ada Cloud server and web app as they were brought here. They are
not where the Glyphh server and platform are developed (those have their own repositories, `glyphh-ai/server` and
`glyphh-ai/platform`), and changes to them are not taken here.

The rrotor plugin, the rrotor client SDKs (`rrotor` on PyPI; `@glyphh-ai/glyphh` on npm until it moves to `rrotor`)
and their contract moved to
[glyphh-ai/rrotor](https://github.com/glyphh-ai/rrotor): changes to those go there.

## How a change gets in

1. Fork the repository and make a branch from `main`.
2. Make one focused change, with its tests, and run the checks the README names.
3. Open a pull request against `main` that says what it changes and why. Link the issue if there is one.
4. A Glyphh maintainer reviews it. It is merged only when the checks pass and every conversation is resolved.

`main` is protected: nobody, maintainers included, pushes to it directly, force-pushes or deletes it. Every change,
ours too, goes through a pull request.

## The plugin

- A change to `plugins/glyphh` raises its version in `.claude-plugin/plugin.json` and in the marketplace, with an
  entry in `plugins/glyphh/CHANGELOG.md`.
- The glyphh skill names only tools the connector has. Their list is in `plugins/glyphh/tests/check.mjs`, taken from
  the server's code; a tool is added to the skill and to that list together, once the server has it.
- `plugins/glyphh/skills/enterprise-ai-architecture` is a copy of the skill in
  [glyphh-ai/enterprise-ai-architecture](https://github.com/glyphh-ai/enterprise-ai-architecture). Change it there
  and copy it here whole; do not edit the copy.
- Run `claude plugin validate --strict plugins/glyphh` and `sh plugins/glyphh/tests/check.sh`. CI runs both
  (`.github/workflows/plugins.yml`).

## The glyphh SDK (`lifecycles/`)

- Run `uv run --group dev ruff check src tests` and `uv run --group dev pytest` in `lifecycles/`. CI runs both on
  macOS, Linux and Windows (`.github/workflows/sdk.yml`).
- Glyphh's defaults (`src/glyphh/defaults/`) are published and hash locked: a change to one is a new release
  of the defaults, with its hashes added to `src/glyphh/published.json` and every earlier release's kept
  (`lifecycles/README.md` says how). glyphh-ai/server carries the same files byte for byte: change both together.

## Releases

Only Glyphh maintainers release. This repository is the plugin's marketplace, so a merge to `main` is the plugin's
release. `glyphh` on PyPI (the lifecycle kit in `lifecycles/`) is published by pushing a tag `sdk-v<version>` on
`main` that matches `lifecycles/pyproject.toml`: `.github/workflows/publish-sdk.yml` builds it and publishes through
PyPI Trusted Publishing (environment `pypi`). The rrotor client is `rrotor` on PyPI, published from glyphh-ai/rrotor.

## Licence

By opening a pull request you agree that your contribution is licensed under the licence of the part you change:
the Apache License 2.0 ([LICENSE](LICENSE); `kernel/`, `benchmarks/` and `plugins/glyphh` carry the same licence in
their own `LICENSE` files). No separate agreement is needed: the pull request is your submission.

## Bugs, questions and security

Bugs and requests: open an issue. Security problems: do not open a public issue; email support@glyphh.ai.
