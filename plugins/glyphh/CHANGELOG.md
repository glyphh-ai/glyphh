# The glyphh plugin's changelog

Newest first. The version is `.claude-plugin/plugin.json`'s and the marketplace's.

## 6.9.0 — 2026-12-11

Stage standards (docs/specs/stage-standards.md in glyphh-ai/server). The `glyphh` skill runs `glyphh/stage-<kind>`
before advancing a stage, fixes the deterministic failures first (re-running named rules with `--only`), runs each
judge as a fresh subagent given only its brief (`stage_judge`, then `stage_judge_done` with citations), and runs the
program again in full before `stage_advance`. It has the new tools `patterns`, `pattern`, `stage_standard`,
`stage_program`, `stage_judge` and `stage_judge_done`. The hook notes each stage program run with its commit and
refuses `stage_advance` until a full, passing run is noted at the head commit (`hooks/stage.ts`); Glyphh's
`stage_standard` gate stays the authority. The ADLC is 1.1.0, with a UX stage of its own; the stage programs ship
in `glyphh` 7.1.0 on PyPI.

## 6.8.1 — 2026-12-11

The lifecycle SDK is `glyphh` on PyPI (7.0.0), no longer `glyphh-sdk`: the hook's refusals and the `glyphh` skill
name `uvx glyphh run <program> …`, `uvx glyphh init …` and `uvx glyphh sign-in`. Glyphh's default programs depend on
`glyphh>=7,<8`.

## 6.8.0 — 2026-12-10

Lifecycles and programs, the build agent's side (docs/specs/lifecycles.md in glyphh-ai/server). A `PreToolUse`
hook (`hooks/register.ts`): in a repository with `.glyphh/project.json` in it or above it, `git commit`, `git push`,
`git merge`, `git tag`, `git rebase` onto the default branch, `git cherry-pick`, `git revert`, `gh pr create`,
`gh pr merge`, `gh release create` and `gh api` writes to pull requests, merges, tags and releases are refused, each
naming the program to run instead; and nothing writes into `.glyphh/glyphh/` anywhere. Elsewhere the hook does
nothing. The `glyphh` skill has the lifecycle's tools (`stage`, `stage_advance`, `lifecycles`, `lifecycle`,
`lifecycle_view`, `programs`, `program`, `program_view`, `revisions`, `revision`, `git_history`, `project_repos`,
`project_repo_add`, `releases`, `release`) and runs git only through Glyphh's programs (start-step, commit, sync,
open-pr, stage-advance, merge, release, glyphh-init, glyphh-update), which ship in `glyphh-sdk`
(`lifecycles/` in this repository).

## 6.7.0 — 2026-12-09

Connecting the repository is a step of the build, done in a panel. With a `repo`, the plan's first step is
Glyphh's own `connect-repo`, done only once Glyphh's GitHub App can read the repository. `repo_connect` shows the
person a panel with the repository and an Install on GitHub button (or the way to add the repository to the App,
or to link GitHub); it checks again by itself and says when it is connected. `repo_access` says whether Glyphh
can read it. The `glyphh` skill never asks in chat whether the App is installed: it shows the panel and waits, and
does the same for anything else the person does outside Claude that Glyphh can check. And the person watches the
build: the skill opens `workplan_view` the moment a build starts or resumes, keeps it as the place to watch, and
gives the project's Dashboard link once.

## 6.6.0 — 2026-12-09

The work plan, watched live. `workplan_view` opens the plan as a live list in the conversation: every step with
its status (blocked while a step it waits on is not done), what it waits on, its standards, screens verified, open
findings, its time and who started it. The `glyphh` skill shows it when the build starts. A plan step may name
the steps it waits on in `after`; without it, a step waits on the step before it in its phase.

## 6.5.0 — 2026-12-09

Design systems. Each org can make its own design systems, empty or started from Glyphh's, which is now the
read-only example every org sees. A project follows one, Glyphh's unless it chose another, and its screens are
checked against that system's patterns, tokens and decisions. New tools: `design_systems`, `design_system`,
`design_system_create`, `design_system_update`, `design_system_delete`, `project_design_system` and
`design_system_view`; `ux_patterns`, `ux_pattern` and `ux_patterns_view` take a `design_system`.

## 6.4.0 — 2026-12-09

The UX design, and the code and the pipeline it ships through. The `glyphh` skill now designs the screens before it
builds them and holds the build to them: Glyphh's design system (`ux_patterns`, `ux_pattern`, `ux_patterns_view`,
`ux_kit`), the project's UX section (`ux_format`, `ux_decide`, `ux_check`, `ux_view`), and the build one screen at a
time (`ux_screen`, `ux_probe`, `ux_verify`, `ux_screens`): a plan step that builds screens is not done until each
built page matches its design. The project's stack and code limits (`stack_format`, `stack`, `code_check`); the
GitHub workflows, third-party packages and their risks (`pipeline_scan`, `pipeline`, `dependencies`,
`pipeline_risk_update`, `pipeline_view`, `dependencies_view`); and checking a Glyphh Verified badge
(`verified_check`).

## 6.3.0 — 2026-12-08

The blueprint. A project now carries the rest of what an architect hands over, and the `glyphh` skill writes and
shows it: components, infrastructure, the data model, sequences, security, payments, high availability and disaster
recovery, and the runnable files (`blueprint_format`, `blueprint`, `artifacts`, `artifact`). Each has a view tool
that opens Glyphh's panel in the conversation (`components_view`, `infrastructure_view`, `data_model_view`,
`sequences_view`, `security_view`, `payments_view`, `resilience_view`, `artifacts_view`). Catalogue entries can
carry a whole blueprint with its files; some are part of a paid plan.

## 6.2.0 — 2026-12-08

The governed build. The `glyphh` skill now takes a build from Glyphh's catalogue through to the Glyphh Verified
mark: start from a catalogue entry (`catalogue`, `catalogue_entry`, `project_create` with `from_catalogue`), design
to Glyphh's standards (`standards`, `standard`), keep the design and plan in the project, check in at every step so
a person can watch and stop the build (`build_checkin`, `plan_step`, `build_note`), audit the code against the
standards (`audit_start`, `audit_finding`, `audit_finish`), and ask Glyphh to verify it (`verification_request`).
`project_view`, `plan_view` and `audit_view` show the build in the conversation, live.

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
