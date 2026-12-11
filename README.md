# Glyphh

This repository is two things:

1. **The Glyphh plugin for Claude Code**, for Glyphh's architecture product: tell Claude what you want to build
   and get an architecture back, kept as a project you open in 3D on the Glyphh platform.
2. **The Ada kernel and its benchmarks**, kept here because [rrotor](https://github.com/glyphh-ai/rrotor) builds
   on the kernel.

More about Glyphh: [glyphh.ai](https://glyphh.ai).

## The plugin: an architecture for what you want to build

```
/plugin marketplace add glyphh-ai/glyphh
/plugin install glyphh@glyphh
```

Then run `/mcp`, pick `glyphh` and sign in, and ask Claude for an architecture: *"how would Timmerman build
this?"* Claude asks what it needs to, designs the architecture in layers with one request traced through it, and
keeps it as a project in your org. You open it on the platform, [platform.glyphh.ai](https://platform.glyphh.ai):
the home is the 3D viewer, `/projects` lists your projects, `/projects/{slug}` shows one.

The plugin ([`plugins/glyphh`](plugins/glyphh), 6.8.1) holds the Glyphh connector (one MCP server at
`https://api.glyphh.ai/mcp`, signed in with your Glyphh account), the skill that works it, and the enterprise AI
reference architecture it designs from. In claude.ai and the Claude apps, add a custom connector with that address
instead. Its README says the rest: [`plugins/glyphh/README.md`](plugins/glyphh/README.md).

## The rrotor plugin, the SDKs and the contract moved

Up to plugin 5.0.0 and SDK 7.0.0 this repository held the clients of a rrotor you host yourself. They are in
[glyphh-ai/rrotor](https://github.com/glyphh-ai/rrotor) now, beside the runtime they are for:

| What | Where it is now |
|---|---|
| The rrotor plugin (was `plugins/glyphh` up to 5.0.0: the rrotor, programs, graph, publish, Ada and glyphh-cli skills, the panel, the file ledger) | `plugins/rrotor` there: `/plugin marketplace add glyphh-ai/rrotor`, then `/plugin install rrotor@rrotor` |
| The `resume-screener` plugin | `plugins/resume-screener` there: `/plugin install resume-screener@rrotor` |
| The rrotor client SDKs (`pip install rrotor`; `npm i @glyphh-ai/glyphh` until npm moves to `rrotor`) | `sdk/python` and `sdk/typescript` there. `glyphh` on PyPI is now this repository's lifecycle kit (7.0.0 and later); the Ada client it was up to 6.2.0 is retired |
| The contract both SDKs are tested against | `contract` there |

If you had `glyphh@glyphh` installed for your rrotor, install `rrotor@rrotor` to keep its skills and its command
(now `/rrotor`). Nothing on your machine has to change.

## Ada: the decision engine

Ada is a classifier that learns from precedent. You describe your cases once as a JSON spec, load past cases with
their outcomes, then ask about a new case. Ada answers from the cases most like it:

- **Precedent, not a language model.** Each case is encoded as a hyperdimensional vector, and an answer is read
  from the precedents nearest to it. No LLM is in the path, it runs on a CPU, and the same case with the same
  precedents gets the same answer.
- **Receipts.** Every answer comes with the precedents it stands on, so each decision can be audited.
- **Typed, calibrated answers.** An answer comes as a choice, a level, a yes or no, a number or a set of labels,
  with probabilities, the expected cost of each choice, and an ask flag when a person should decide instead.
- **Hands off what it's unsure of.** Cases Ada isn't sure about go to an LLM or a person. Their answers become new
  precedents, one confirmed case at a time.

Ada is open source and is not a service Glyphh hosts: Ada Cloud (`ada.glyphh.ai`) is shut down. It answers where
you run it, in a [rrotor](https://github.com/glyphh-ai/rrotor) you host yourself, which keeps your Ada models and
answers the Ada API. rrotor installs the kernel from this repository at a pinned commit, which is why the kernel
lives on here.

The benchmarks below are experiments, not validated production results.

## What is here

| Folder | What |
|---|---|
| [`plugins/glyphh`](plugins/glyphh) | The Glyphh plugin for Claude Code: the connector, the glyphh skill, and the reference architecture. [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json) is its marketplace |
| [`lifecycles`](lifecycles) | `glyphh` on PyPI (7.0.0 and later), the SDK Glyphh's lifecycle programs run on, with Glyphh's default lifecycle (`glyphh/adlc@1.0.0`) and programs, copied into a repository's `.glyphh/glyphh/`, and the JSON Schemas of `lifecycle.json` and `program.json` the server checks against too |
| [`kernel`](kernel) | `glyphh_kernel` and `glyphh_spec`: Ada's engine itself, Python whose one dependency is numpy (Postgres/pgvector storage optional), plus its lexicon and tests. rrotor depends on it |
| [`benchmarks`](benchmarks) | Ada against Claude on public data (Banking77, German Credit), plus earlier experiments in `benchmarks/research` |
| [`demos/expenses`](demos/expenses) | The expense-approvals demo |
| [`server`](server), [`platform`](platform) | A snapshot of the Ada Cloud server (Python, Postgres + pgvector, Redis) and the web app in front of it (Hono + React), as they were when brought here. Not what runs `api.glyphh.ai` and `platform.glyphh.ai` today |

`kernel` (from `ada-private`), `benchmarks/research` (from `benchmarks`) and `demos/expenses` (from
`ada-expenses-demo`) brought their history with them, and those old repos are archived and point here. `server` and
`platform` came with their history too, but **glyphh-ai/server and glyphh-ai/platform are not archived here**: they
are their own repositories, where the Glyphh server and platform are developed (the architecture product: the
connector, projects, accounts and billing, and the 3D viewer). The two folders here are the older Ada Cloud code
and are not kept in step with them.

## Run the kernel

On its own, with no server:

```bash
cd kernel
python -m pip install -e '.[dev]'
python -m pytest -q
```

```python
from glyphh_spec import Model, Spec
model = Model(Spec.from_json(spec_json), path="tickets.db")
model.record(data, outcomes={"team": "billing"})   # data in the spec's shape
model.decide_all(new_case)                          # every output: outcome, probabilities, receipts
```

`kernel/README.md` covers the spec, typed outputs, calibration, the thread reads and the stores.

The Ada Cloud snapshot, with Postgres and Redis:

```bash
cd server
docker compose up --build              # the API; --profile ada adds the Ada workers
docker compose --profile test run --rm --build test
```

Its image installs the kernel from `glyphh-ai/ada-private`, at the commit `server/uv.lock` pins. That repo is now
public and archived. The Dockerfile still reads it over SSH with a deploy key (the build secret `ada_deploy_key`).
To build without a key, remove the `insteadOf` line and the key wrapper from `server/Dockerfile`, or point the
dependency at `../kernel`. [`server/README.md`](server/README.md) has the settings, and
[`platform/README.md`](platform/README.md) covers the web app.

## Check the plugin

```bash
claude plugin validate --strict .
claude plugin validate --strict plugins/glyphh
sh plugins/glyphh/tests/check.sh
```

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 Chris Timmerman / Glyphh AI LLC. The plugin
in [`plugins/glyphh`](plugins/glyphh) carries its own [LICENSE](plugins/glyphh/LICENSE).
