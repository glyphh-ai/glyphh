# The glyphh plugin's changelog

Newest first. The version is `.claude-plugin/plugin.json`'s and the marketplace's.

## 6.1.0 — 2026-12-08

An architecture is shown in the conversation. The connector has three view tools, each opening Glyphh's MCP app
panel: `architecture_view` (the 3D world), `architecture_layers` (the layers flat) and `architecture_sequence` (the
traced request as a sequence diagram), for a project by `slug` or, with none, the reference architecture. `project`,
`project_create` and `project_update` open the same panel. The `glyphh` skill says to use them and never to draw an
architecture by hand.

## 6.0.0 — 2026-12-07

Breaking. The plugin is now Glyphh's architecture product: you tell Claude what you want to build and get an
architecture back, kept as a project you open in 3D on [platform.glyphh.ai](https://platform.glyphh.ai).

**Added**

- **The Glyphh connector** (`.mcp.json`): one MCP server, `glyphh`, over HTTP at `https://api.glyphh.ai/mcp`. Run
  `/mcp` and sign in to `glyphh`.
- **The glyphh skill**: how Claude makes an architecture with the connector's tools (`search`, `projects`,
  `project`, `project_create`, `project_update`, `project_delete`, `architecture_format`, and the account's
  `whoami`, `plan`, `usage`, `plans`, `upgrade`, `billing_portal`, `members`, `invite`): the requirements first,
  the document's format read before writing, layers bottom to top with zones, items and a traced request, the
  project made as a draft, filled in, marked ready, and its link given; and what each refusal means (the plan's
  project limit, a document with problems, one past 512 KB, ready with no architecture).
- **The enterprise-ai-architecture skill**: the reference architecture and the page that draws it, a copy of
  [glyphh-ai/enterprise-ai-architecture](https://github.com/glyphh-ai/enterprise-ai-architecture)'s skill,
  unchanged. The glyphh skill designs from it.
- `tests/check.sh`: the manifests agree, the connector's address, the skill names only tools the connector has,
  and the reference architecture's own check.

**Moved to [glyphh-ai/rrotor](https://github.com/glyphh-ai/rrotor)**

Everything the plugin was up to 5.0.0, as the `rrotor` plugin (6.0.0 there): the rrotor, rrotor-programs,
rrotor-graph, publish, ada and glyphh-cli skills, the hooks module with its panel and commands (`/glyphh`, now
`/rrotor`), the file ledger, and `rrotor.sh`. The `resume-screener` plugin, the SDKs (`glyphh` on PyPI,
`@glyphh-ai/glyphh` on npm) and their contract moved with it.

```
/plugin marketplace add glyphh-ai/rrotor
/plugin install rrotor@rrotor
```

An install of `glyphh@glyphh` that updates to 6.0.0 no longer has the rrotor skills, the `/glyphh` command or the
ledger: install `rrotor@rrotor` to keep them. `~/.glyphh`, the container and its volume are untouched.

## 5.0.0 and before

The rrotor plugin's history, from 0.1.0 to 5.0.0, is in
[glyphh-ai/rrotor, plugins/rrotor/CHANGELOG.md](https://github.com/glyphh-ai/rrotor/blob/main/plugins/rrotor/CHANGELOG.md).
