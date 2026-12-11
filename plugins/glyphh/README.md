# glyphh

The Glyphh plugin for Claude Code, 6.8.1 (release notes: [CHANGELOG.md](CHANGELOG.md)): architectures for what you
want to build.

Tell Claude what you want to build. It asks what it needs to, works out the architecture ("how would Timmerman
build this"), and keeps it in Glyphh as a project: the requirements, the architecture in layers with the parts in
each, and one request traced through it. You open the project on the Glyphh platform,
[platform.glyphh.ai](https://platform.glyphh.ai), and see it drawn in 3D.

```
/plugin marketplace add glyphh-ai/glyphh
/plugin install glyphh@glyphh
```

Then run `/mcp`, pick `glyphh` and sign in. After that, ask: *"Give me an architecture for a claims intake system
that reads email and files into our Salesforce."*

## Parts

| Part | What |
|---|---|
| The Glyphh connector ([`.mcp.json`](.mcp.json)) | One MCP server, `glyphh`, over HTTP at `https://api.glyphh.ai/mcp`. You sign in with your Glyphh account; Claude Code handles the sign-in. Its tools list, read, create, change and delete your org's projects, answer the architecture document's format, and reach your account (plan, usage, members) |
| The glyphh skill ([`skills/glyphh/SKILL.md`](skills/glyphh/SKILL.md)) | How Claude works the connector: get the requirements straight, read the document's format, design the layers bottom to top with a traced request, make the project as a draft, fill in the architecture, mark it ready and give you its link; and what each refusal means |
| The reference architecture ([`skills/enterprise-ai-architecture`](skills/enterprise-ai-architecture)) | The enterprise AI reference architecture Claude designs from: seven layers, the products in each, the rules between them, a traced request, and the page that draws it in 3D. A copy, unchanged, of the skill in [glyphh-ai/enterprise-ai-architecture](https://github.com/glyphh-ai/enterprise-ai-architecture) |

| The lifecycle hook ([`hooks/register.ts`](hooks/register.ts)) | In a repository that follows a Glyphh lifecycle (a `.glyphh/project.json` in it or above it), refuses raw `git commit`, `git push`, `git merge`, `git tag`, `git rebase` onto the default branch, `gh pr create`, `gh pr merge` and `gh release create` (and their equivalents), and any write into `.glyphh/glyphh/`, naming the Glyphh program to run instead. Anywhere else it does nothing |

The plugin runs no program on your computer and writes no file; its hook only reads the command Claude is about to
run. The programs it points to are Glyphh's, run with `uv` from the repository's `.glyphh/` on `glyphh` (PyPI). What
the plugin sends goes to `api.glyphh.ai`, through the connector, when Claude calls one of its tools.

In claude.ai and the Claude apps there are no plugins: add a custom connector with the address
`https://api.glyphh.ai/mcp` in Settings, Connectors.

## Plans

A project is one architecture. Free holds 3 projects, Pro 25, Team and Enterprise have no limit. The plan is the
org's, flat, never per seat. Ask Claude *"what plan am I on"* or *"upgrade to Pro"*.

## The rrotor plugin moved

Up to 5.0.0 this plugin was Claude Code working with a rrotor you host yourself (the rrotor, programs, graph,
publish, Ada and glyphh-cli skills, the `/glyphh` panel, the file ledger). All of that moved, with the SDKs
(now `rrotor` on PyPI; `@glyphh-ai/glyphh` on npm) and their contract, to
[glyphh-ai/rrotor](https://github.com/glyphh-ai/rrotor):

```
/plugin marketplace add glyphh-ai/rrotor
/plugin install rrotor@rrotor
```

Its command there is `/rrotor`. Nothing on your machine has to change: `~/.glyphh`, your container and its volume
are used as they are.

## Test

```bash
claude plugin validate --strict plugins/glyphh
sh plugins/glyphh/tests/check.sh
```

`tests/check.sh` runs `tests/check.mjs` (plugin.json and the marketplace agree on the name and version;
`.mcp.json` is the one server at `https://api.glyphh.ai/mcp`; the glyphh skill names only tools the connector
has, and all of them) and then the reference architecture's own check
(`node skills/enterprise-ai-architecture/scripts/check.mjs skills/enterprise-ai-architecture/site`). Neither
calls the connector. The list of tools in `tests/check.mjs` is taken from the server's code; when the connector
gains or loses a tool the skill speaks of, change both.

## Licence

Apache-2.0: see [LICENSE](LICENSE). `skills/enterprise-ai-architecture` bundles three.js (MIT) in `site/vendor`.
