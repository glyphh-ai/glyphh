---
name: rrotor
description: Install, update, start and connect rrotor, the local Glyphh runtime that hosts the person's programs, CLIs and apps in a container on their machine, and drive it from Claude Code (deploy, call, approvals, secrets, schedules, triggers and hooks, the dead letter, CLIs and agents, connections to outside MCP servers, publishing, reviews by the admin, revoking and purging a program, each program's DuckDB tables, the data catalog, lineage and the access plan, the rules every run is held to, the licence, and the Ada models rrotor keeps itself). Use when the person asks to install, set up or update rrotor or "the runtime", to run a program or a CLI locally in a sandbox, to schedule a program or have it run on an event or a webhook, to connect a program to an MCP server or a Glyphh-managed app, to approve or reject a change waiting for review, to say who may read which data or call which program on their rrotor, to set the rules runs are held to, to see whether a licence is held, to make or ask an Ada model on their rrotor, to host a rrotor, make a rrotor on Glyphh, or show, resize, start, stop or delete their Glyphh-hosted rrotor (`<slug>.glyphh.app`, a paid monthly plan), or when rrotor's tools (programs_list, program_call, cli_run, app_publish, duck_query, ada_decide, connections_list, ...) are missing, some of them are missing (an older rrotor: update it), or rrotor is not answering. Ada models in Ada Cloud are the ada skill's.
---

# rrotor, the local runtime

rrotor is a runtime the person installs on their own machine: one container (`ghcr.io/glyphh-ai/rrotor`), its API on
`127.0.0.1:7777` only, everything it keeps on one named volume. It hosts three things:

- **Programs**: a folder with a `glyphh.json` manifest and `program.py`, deployed by commit, run in a sandbox
  (bubblewrap, seccomp, Landlock, an egress proxy that allows only the hosts the manifest names), with a local
  secrets vault, cron schedules the runtime fires itself, a SQLite database (`ctx.db`), a DuckDB database of its
  own (`ctx.duck`) and approvals that wait for the person. A function can name a page that Claude shows in the
  conversation (an applet).
- **CLIs**: a kind of program (`"kind": "cli"`): a pinned command-line tool (gh, the glyphh command, a team's own)
  installed into the runtime and run one command at a time in the same sandbox. The vendors' agent CLIs (claude,
  codex, gemini, cursor, grok, copilot) and glyphh come built in.
- **Apps**: a kind of program (`"kind": "app"`): what Claude made, published for the organisation's people (the
  `publish` skill).

It also keeps:

- **The graph**, its semantic layer: one knowledge graph of the organisation's data (nodes, edges and search),
  written by pipelines and read by apps, programs and Claude, with claims checked against rules by proof
  (`reason_check`). The `rrotor-graph` skill.
- **Ada models** of its own: each a folder on the volume, run by Glyphh's kernel in the daemon, with no LLM
  (below). Models in Ada Cloud (`ada.glyphh.ai`, through the Glyphh connector) are separate: the `ada` skill.
- **The data catalog and the access plan**: every dataset it holds (each program's DuckDB tables, files and SQLite
  database, each graph node type, each Ada model), and one plan that every read and write of them passes.
- **Rules every run is held to**, checked by proof when a run ends, outside the program.

How to write a program, a CLI or an applet is the `rrotor-programs` skill. rrotor is open source (Apache-2.0) and
complete without a licence: no tiers, no node limits, nothing gated but what needs Glyphh's own services (the
licence, below). Glyphh's server is optional: linked, it vouches for sign-ins, carries apps to the organisation's
catalogue and sends the organisation's licence key. Nothing of a run goes through Glyphh, but a call of a
Glyphh-managed connection.

## Install and connect

Everything goes through `scripts/rrotor.sh` in this skill's folder (`${CLAUDE_SKILL_DIR}`; in the plugin,
`skills/rrotor/scripts/rrotor.sh`); every answer is one JSON line. Run it with Bash:

```sh
sh "${CLAUDE_SKILL_DIR}/scripts/rrotor.sh" install
```

It finds a container runtime (Apple's `container` on macOS 26 on Apple silicon, then OrbStack, then Docker; or
`--runtime container|orbstack|docker`), makes a local token once (kept 0600 in `~/.glyphh/rrotor/token`, never
printed: the container gets only its SHA-256), pulls `ghcr.io/glyphh-ai/rrotor:<the version this plugin pins>`,
and runs it as `glyphh-rrotor`, published on `127.0.0.1:7777` only, with the volume `glyphh-rrotor-data` at `/data`
and, under Docker or OrbStack, the security options rrotor's sandbox needs (`seccomp=unconfined`,
`systempaths=unconfined`, and `apparmor=unconfined` on Linux; a read-only root and a tmpfs `/tmp`). Then it waits
for rrotor to answer and checks its token. Running it again changes nothing that is right; a new token or image makes
the container again and keeps the volume. `--port N` moves the port; `--image IMAGE` runs a local build (`--image
pinned` goes back).

- `{"ok": false, "error": ...}`: say the error in one line. No container runtime: it names what to install; the
  person installs it, never you. A pull refused: the image may not be public yet (say so; `--image` takes a local
  build).
- `"sandbox_ready": false` or a `hint`: rrotor answers but refuses runs until the host is fixed; say the hint.

Then connect it to Claude Code, which adds rrotor's MCP server for the person (user scope), the token read from its
file:

```sh
sh "${CLAUDE_SKILL_DIR}/scripts/rrotor.sh" connect
```

That runs exactly:

```sh
claude mcp add --transport http --scope user rrotor http://127.0.0.1:7777/mcp \
  --header "Authorization: Bearer $(cat ~/.glyphh/rrotor/token)"
```

If `claude` is not on the PATH, give the person that line to run themselves (`mcp-command` prints it). Never print
the token or put it in the chat. Then ask them to restart Claude Code (or open `/mcp`) so rrotor's tools load.

**The link to Glyphh.** `connect` (and `start`) also link the rrotor to Glyphh when this machine is signed in
(`~/.glyphh/install.json`, from `/glyphh signin` or asking Claude to sign in): the server issues the local runtime's token to
this sign-in (`POST /v1/runtime/local`), the script hands it to rrotor (`PUT /v1/runtime/token`, on loopback, never
printed) and waits up to twenty seconds for the link to come online; the answer's `link` is `linked`, `connecting`
(it will show once online), `skipped` (not signed in: say to run `/glyphh signin`, then `link`), or a stop state to
say plainly. `link` does only that, any time (asking again rotates the token). Linked, the rrotor shows on the
platform's Runtimes page and the apps published to it reach the organisation's catalogue (the `publish` skill);
unlinked, it still runs everything locally. The mod does the same with `/glyphh link` and the Account section's
**link**.

`status` says whether the container runs and answers, its version, the release this plugin pins (`pinned`) and
whether the running one is behind it (`update_available`), the link's state (`online`, `no_token`, `connecting`, …)
and its runtime id; `start` and `stop` do what they say; `uninstall` removes the container and the MCP entry and
keeps the volume; `uninstall --purge` also deletes the volume (every program, run, schedule, secret, table and
model) and the token: only when the person asks for exactly that.

**Updating.** Each plugin release pins the rrotor release it was made against; a rrotor behind it lacks what the
newer plugin and skills expect (a rrotor before 0.2.0 has no `app_publish`, before 0.3.0 no React pages, documents,
diagrams or images, before 0.4.0 no graph and no secrets form, before 0.11.0 no reviews, applets, DuckDB, data
catalog, access plan, rules, `reason_check`, Ada models or agent sessions, before 1.1.0 no connections, calls between
programs, triggers, hooks, retries and the dead letter, contracts, publication, lineage or licence). When the person asks to update rrotor,
when `status` says `update_available`, or when a tool this skill names is missing from `mcp__rrotor__*` while others
are there:

```sh
sh "${CLAUDE_SKILL_DIR}/scripts/rrotor.sh" update
```

It pulls the pinned release, makes the container again on the same volume, port and token (every program, run,
schedule, secret and app stays), drops any developer `--image` override, waits for it to answer and links it again.
The answer says `from` and `to`. Then say that Claude Code loads rrotor's tools again at `/mcp` or its next start:
the session that ran the update still holds the old tool list. The Account section of `/glyphh` shows the same:
"Update to <version>" beside this machine's rrotor, with **update** doing exactly this, and `/glyphh update` does it
from the prompt (the platform's Runtimes page gives that command beside a local rrotor on an older version).

When the person wants it kept up to date by itself:

```sh
sh "${CLAUDE_SKILL_DIR}/scripts/rrotor.sh" auto-update on
```

Then each Claude Code session start updates it in the background when it is behind the release this plugin pins
(never a developer's own `--image`); `auto-update off` turns it off. It is off until asked: an update restarts the
container, which stops runs in flight.

## A rrotor hosted by Glyphh

The same rrotor can run on Glyphh instead of the person's machine: one an organisation, run by Glyphh on Fly at
`https://<slug>.glyphh.app` (its apps, its MCP at `/mcp`, its REST API), its people signing in through Glyphh, its
`/data` volume snapshotted daily and kept 5 days. **It costs money**: it needs one of the paid monthly hosted plans,
listed with their prices by `GET /v1/plans` (now Hosted Micro $29.99, Hosted Small $99, Hosted Standard $199 and Hosted
Performance $399 a month; micro and small stop when idle and start on the next request, standard and performance are
always on). Only the org's admin may make, resize, start, stop or delete it; anyone in the org may see it.

When the person asks to "host a rrotor", "make a rrotor on Glyphh", or to see or change their hosted one, use the
account mod's `glyphh_hosting` tool (it needs the sign-in: call `glyphh_login` first if it answers `signed_out`).
Every answer is JSON with `text` (say it plainly), `isError`, `state`, `next` (the exact call to make next, or null
once it is done), and `url`, `mcp_url` or `rrotor` when there is one. None of these answers is a failure: follow `next`.

1. To make one, call `{action: "create"}` straight away. Do not ask for a size or a slug: the size left out is the one
   the org's plan sells, else micro; the slug left out, the server makes it from the org's name. Pass them only if the
   person named them.
2. It answers `state: "agreement_needed"` with exactly what will happen and what it costs ("Will make
   acme.glyphh.app on Hosted Micro, $29.99/month, charged to the card on file."). **Say that to the person and wait
   for a clear yes.** Then call `next` exactly as given (`{action: "create", size, slug?, agreed: true}`). Never pass
   `agreed: true` without a yes.
3. `state: "checkout"`: the org has no subscription yet; the checkout page is open in the browser pane (else give the
   person `url`). Once they say it is paid, call `next`. `state: "exists"`: the org has one already (one an org); say
   its address and `mcp_url`. `state: "size_needed"`: a size asked is not sold; `next` is the call with the default.
   `state: "hosting_off"`: Glyphh is not selling hosting now; say so.
4. `state: "created"`: it is made, waited for until it answers at its address (up to about 2 minutes; `running` says
   whether it does yet, and if not, `next` is `show` to call in a minute), and added to Claude Code as the MCP server
   `rrotor-<slug>` at `mcp_url` (`https://<slug>.glyphh.app/mcp`, user scope, no token). Tell the person to open `/mcp`
   and sign in to `rrotor-<slug>` through Glyphh; its tools are then `mcp__rrotor-<slug>__*`, the same tools this
   skill describes for the local rrotor. If the answer says to connect it themselves, give them that one command.
   `{action: "show"}` says plainly whether the org has one, its state and address, and how to make one.
5. `{action: "resize", size}`: another hosted plan, prorated, and the machine with it (Fly restarts it). It also
   changes what the org pays: it answers `agreement_needed` with the new price; get a yes, then call `next`.
6. `{action: "start"}`, `{action: "stop"}`: stopped, its running time stops counting but its volume is still charged,
   and a request at its address starts it again.
7. `{action: "delete", confirm}`: deleting takes its programs, data, volume and snapshots for good. Ask the person to
   type its slug, and pass exactly what they typed as `confirm`; never fill it in yourself. Deleted, it leaves Claude
   Code; the hosted plan stays until they change it (`/glyphh billing`), so say that.

The person can do the same themselves with `/glyphh host` (`show`, `create [<slug>] [<size>]`, `resize <size>`,
`start`, `stop`, `delete <slug>`). Refusals come back in the server's words: `E_FORBIDDEN` (not the org's admin),
`E_CONFLICT` (one already, or the slug taken), `E_UNAVAILABLE` `hosting_off` (Glyphh is not selling hosting right
now). A hosted rrotor needs no `rrotor.sh`: no container, no local token, no `link` (it is linked by Glyphh).

**Public or private.** A hosted or self-hosted rrotor is `private` by default (only its org's members may connect);
`public` lets anyone with a Glyphh account connect as a plain caller, never its admin. Glyphh keeps the setting.
Through the Glyphh connector, the org's admin sets it with `runtime_visibility {visibility, runtime_id?}` (no
`runtime_id`: the org's hosted rrotor; a self-hosted one's id comes from `self_runtimes`); on the rrotor itself, with
its `visibility` tool (below). Making one public is the person's decision: ask, never on your own.

## Using it

Once connected, rrotor's tools are `mcp__rrotor__*`:

| Tool | Does |
|---|---|
| `programs_list {classification?, consumes?, produces?, q?}` | Programs, CLIs and apps: their versions, the active one, functions (with each one's `ui` page), `contract`, and `state` (`active`, `pending`: waiting for the admin, `revoked`, `inactive`); narrowed by a contract's classification, a dataset it consumes or produces (`connection:crm` too), or words |
| `program_deploy {repo, commit, token?}` | A commit of a GitHub repo (`owner/name`, the full 40-character SHA) as the next version; where deploys are reviewed, `state: pending` with its `review` request |
| `program_call {program, function?, inputs?, version?, clearance?}` | Opens a run; the first Result: `done` (data), `needs_input`, `needs_approval` (step, prompt), `failed` (step, reason) |
| `program_continue {run_id, answer}` | Answers a waiting run: `{"approved": true}` or `false` for an approval, the value for an input |
| `program_cancel`, `run_status`, `run_log` `{run_id}` | Stop a run; its state; its log |
| `approvals` | Runs waiting for the person |
| `program_remove {name, version?, purge?}` | Removes a program, a CLI or an app with all that is its alone (versions, files and data, secrets, schedules, its DuckDB database, its own ruleset and catalog entries); with `version`, one version that is not the active one. Not undone. What it wrote to the graph stays unless `purge` (the admin's) pulls it: the answer's `graph` counts it, so ask the person whether to purge when it wrote any |
| `reviews {state?}`, `program_approve {request, note?, purge?}`, `program_reject {request, note?}` | The changes waiting for the admin, and the admin's decision (below) |
| `program_revoke {program, purge?, note?}`, `program_restore {program, version?}` | The admin takes a program out of use and brings it back |
| `program_data {program}`, `program_purge {program}` | What a program keeps here, counted (removed or not); the admin pulls what it alone wrote |
| `<program>__<function>`, `<app>__open` | A program's or an app's page, shown in the conversation (applets, below) |
| `secrets_form {program}` | Shows the person a form to set the program's secrets themselves: what they type goes to rrotor's vault, never into the chat |
| `secrets_list {program}`, `secret_set {program, name, value}`, `secret_delete` | A program's secrets: names back, never a value |
| `schedules_list`, `schedule_pause`, `schedule_resume` `{program, name}` | The schedules rrotor fires itself: next fire, last run, skips, paused or not |
| `runs_dead {program?}`, `run_replay {id}` | The triggers' dead letter (events whose runs failed past their `retry`, or that their chain refused), newest first; one run again as a fresh chain, the admin's alone (below) |
| `connections_list {program?}`, `connection_test {program, connection}` | Each program's connections (the kind, the server or app, the tools in scope, whether its credential or licence is in place; never a secret); one `tools/list` of a connection's server, each tool with `in_scope` (below) |
| `visibility {visibility?}` | Who may connect: `private` (its org's members, the default) or `public` (anyone with a Glyphh account, as a plain caller). With none, read; with one, set, the admin's alone (`E_ADMIN`), refused while it has no live link to Glyphh (`E_LINK_OFFLINE`) and on a local rrotor (`E_NOT_SELF_HOSTED`: only a self-hosted or a hosted one has a public address) |
| `license_show` | The licence held: `none`, `valid`, `expired` or `bad`, with `licensed`, its tier and expiry; never the key (below) |
| `clis_list`, `cli_run {cli, args, stdin?, files?}` | The CLIs (`builtin`, `signed_in` for the caller, `agent`); one command: exit code, stdout, stderr and the files it made, or `needs_approval` |
| `cli_login {cli}` | Signs a CLI in from the person's phone, into their own HOME on the rrotor (each signed-in person signs in as themselves) |
| `agent_start {cli, prompt, files?}`, `agent_prompt {run_id, prompt}`, `agent_stop {run_id}` | A session with an agent CLI over the Agent Client Protocol, only where the owner set `RROTOR_AGENT_SESSIONS=on` (else `E_AGENT_SESSIONS`: a program runs the agent with `ctx.agent`) |
| `graph_schema`, `graph_search`, `graph_node`, `graph_nodes`, `graph_neighbours`, `graph_upsert`, `graph_delete`, `reason_check` | The graph, rrotor's semantic layer, and claims checked against rules by proof (the `rrotor-graph` skill) |
| `duck_tables {program}`, `duck_query {program, sql, params?, limit?, use?}` | A program's DuckDB tables, read as the access plan grants them: one `SELECT`, never a write |
| `catalog_list {kind?, owner?, tag?, query?}`, `catalog_show {dataset}`, `catalog_describe {dataset, description?, tags?, classification?, owner?}` | The data catalog: every dataset here (each with `fresh`), and what an operator says of one |
| `datasets_find {q?, kind?, owner?, tag?, classification?}`, `lineage {dataset, direction?, depth?}` | Datasets found with who produces and consumes them; where a dataset comes from (`up`) or what comes of it (`down`). Metadata only, granting nothing |
| `access_show {version?}`, `access_set {grants?, defaults?}`, `access_check {principal, action, dataset, at?, clearance?, roles?}` | The access plan: read it, write a new version, ask what it would decide with nothing touched (`action: "call"` with `callee: "<program>.<function>"` in place of `dataset` checks a grant of call) |
| `rules_show`, `rules_set {name?, title?, vars?, rules?, on_broken?}`, `rules_remove {name}` | The rules every run is held to, the facts they may bind and the runs that broke them |
| `ada_models`, `ada_model_create`, `ada_record`, `ada_decide`, `ada_query`, `ada_grade`, `ada_forget`, `ada_learn`, `ada_spec`, `ada_settings`, `ada_versions`, `ada_backtest`, `ada_job`, `ada_beam`, `ada_model_delete` | The Ada models this rrotor keeps (below) |
| `apps_list` | The apps published to this rrotor: name, title, type, version, roles, review state, Open URL |
| `app_publish {name, title, description, type?, roles?, files, entry?, functions?, program?, graph?, ada?, ...}` | One file (a page, a document, a diagram, an image; a PDF or an image as `{"base64": …}`) as a new version of an app, awaiting review in the organisation's catalogue (the `publish` skill) |
| `audit_query {since?, until?, kind?, program?, run_id?, limit?}` | The audit log, always kept |
| `cluster_status` | The cluster as this node sees it (a standalone node says so) |

The organisation's catalogue of apps is the Glyphh connector's (`https://api.glyphh.ai/mcp`): `apps {q?, page?,
state?, type?}` lists them as cards (search, a type filter, Open; a reviewer sees Awaiting review with Approve and
Reject), `app_approve`, `app_reject {reason}` and `app_retire` act on one by id; `whoami` says whether the person is
a reviewer (`reviewer`) and their groups.

- **A folder on this machine** deploys with the script (the MCP tool takes a GitHub repo): commit first, then
  `sh "${CLAUDE_SKILL_DIR}/scripts/rrotor.sh" deploy /abs/path/to/program` (HEAD, or a commit after
  the folder). It sends a git bundle of that commit; nothing else of the machine goes to rrotor.
- **Approvals are the person's.** On `needs_approval`, show them the `prompt` word for word and continue only with
  what they said. Never approve on your own, and never to get past a step. A waiting run expires after 15 minutes.
- **Secrets come from the person, through the form.** When a run fails `E_SECRET_MISSING` (it names the missing
  ones) or a program that declares secrets was just deployed, call `secrets_form`: the person types each value into
  the form and it never passes through the chat. Never ask them to paste a key or a password into the chat. Where no
  form shows (a terminal), the tool's answer says how they set it themselves. A value they put in the chat anyway and
  ask you to set goes to `secret_set`: never repeat it back, write it to a file or put it in
  a repo.
- **A CLI command** runs only if its arguments match the CLI's `allow` patterns (else `E_CLI_DENIED`: say which
  patterns it takes); one matching `approvals` waits for the person like a program's approval. A CLI that needs a
  sign-in: `cli_login` answers `needs_input` with an address (and a device code) for the person to open on their
  phone; `program_continue` brings back the code the page shows (nothing to bring for a device code).
- **Removing is not undone.** Say what goes (`program_data` first, when it keeps data) and remove only what the
  person named.
- A refusal is `{error: {code, message}}`: say the message. `E_AUTH`: the token in Claude's MCP entry is not
  rrotor's (run `connect` again). Not answering: `status`, then `start` or `install`.

### Reviews, revoking and purging

The rrotor's owner may have changes to programs wait for its **admin** (`RROTOR_REVIEW`: `off`, the default, `all`,
or any of `create`, `update`, `remove`). The admin is the local token (a local rrotor's owner), a Glyphh sign-in
whose role is `admin`, or a runtime key named in `RROTOR_ADMIN_KEYS_SHA256` (none named: every runtime key is). The
admin's own changes never wait.

- A change that waits (a deploy, an app published, a removal) answers `state: pending` with its `review` request
  (`{id, op, program, version, ...}`); nothing changes until the admin decides. Say so, and who decides.
- `reviews` lists what waits, which changes wait here and whether the caller is the admin. The admin decides each
  with `program_approve` (a deploy's version made active; a removal done, `purge` pulling its graph data too) or
  `program_reject` (a deploy's version removed; a removal not done). The decision is the person's: ask, never
  decide for them. A request whose version is gone is `E_REVIEW_STALE`: reject it.
- `program_revoke` leaves a program with no active version (not callable, its schedules do not fire, its applets
  are not listed; its versions, files and secrets stay); `program_restore` brings it back. A deploy of a revoked
  program always waits for review.
- Every graph write is kept by the program that made it. `program_data` counts what a program wrote (`nodes` and
  `edges` it alone wrote, `shared_nodes` and `shared_edges` another writer wrote too); `program_purge`, or `purge`
  on a revoke, a removal or an approved removal, deletes what it alone wrote and empties its data folder while it
  has no active version. Not undone. What it recorded to Ada models stays with the model.
- The admin also says who may connect: `visibility {visibility: "public"}` or `"private"` (above).
- Not the admin: `E_ADMIN`.

### Applets: pages in the conversation

A function whose manifest names a page (`"ui": "panel.html"`) is its own tool, `<program>__<function>`: calling it
runs the function and Claude shows the page with the run's Result. An app's page is `<app>__open`. Only active
versions are listed, and an app's page only for a caller who may open it. The page calls the program's functions
with `window.rrotor.call(function, inputs)` (the `rrotor-programs` skill).

### Connections: outside tool servers a program calls

A program's `glyphh.json` may name `connections`, the outside MCP servers its functions call with
`ctx.connection(name)` (how to write one: the `rrotor-programs` skill). rrotor makes each call itself, never the
sandbox, so a scheduled run does not depend on any agent CLI's own MCP settings, and every call is scoped, audited
(`connection.call`, never its arguments) and counted.

- `{"mcp": "https://...", "tools": [...]}` is the organisation's own MCP server: free, no licence. Its credential,
  when it needs one, is the program's secret `CONNECTION_<NAME>` (`CONNECTION_CRM` for `crm`), sent as the whole
  `Authorization` header value (`Bearer ...`): set it with `secrets_form` like any secret; not set, no auth.
- `{"app": "<app>", "tools": [...]}` is a Glyphh-managed connection: a Pipedream app slug, signed in once per
  organisation on Glyphh. It needs a licence and a linked rrotor (`RROTOR_SERVER`): without a licence a call is
  refused `E_LICENSE_REQUIRED`, without a server `E_CONNECTION_SERVER`. Without a licence, connect the tool's own MCP
  server instead.
- `tools` is the scope: a tool outside it is refused `E_CONNECTION_TOOL`, and none listed means nothing may be
  called. To pick the scope with the person, deploy the program with the connection, call `connection_test
  {program, connection}` (one `tools/list` of the server, each tool with `in_scope`), agree the tools, and deploy
  again with them listed. `connections_list` shows whether each is ready (an MCP server's credential set or not; a
  managed one's licence).
- A program with connections runs on a cluster's head, which keeps the vault.

### Triggers, hooks and the dead letter

Beside its schedules, a function can run on events: its `on` in the manifest names a dataset's publication, another
function's completion, a graph type written, or a hook (the `rrotor-programs` skill). Each event runs the function
at most once, from a durable queue on the head.

- **A hook** is `POST /v1/hooks/<program>/<function>` with the header `Rrotor-Event-Id` (1 to 200 characters) and any
  JSON body (64 KB at most), to a function whose `on` has `{"hook": true}`: the URL an outside system posts to. The
  same event id sent twice runs once. A full queue answers 503 `E_QUEUE_FULL` with `Retry-After`: the sender keeps the
  event and sends it again.
- **Retry, then dead letter:** a triggered run that ends other than `done` goes again as the function's `retry`
  says; after that its event is dead letter. `runs_dead` lists them, with the code and reason; `run_replay {id}`
  runs one again as a fresh chain, attempts from 0, and is the admin's alone (`E_ADMIN`). Replay only what the person
  asks to, once the cause is fixed.
- A loop (a function triggered by its own publication, or A triggering B triggering A) goes straight to dead letter,
  `E_CALL_CYCLE` or `E_CALL_DEPTH`, never retried.

### The licence

rrotor works whole without a licence: every program, CLI, app, the graph, Ada, DuckDB, the rules, the audit log, a
cluster of any size and MCP connections to the organisation's own servers. A licence from Glyphh adds only what needs
Glyphh's own services: signing in through Glyphh (the apps' browser sign-in and a Glyphh sign-in as a bearer; without
one those answer `E_LICENSE_REQUIRED` and callers use the local token or runtime keys), Glyphh-managed connections,
and the organisation's app catalogue review on Glyphh (without one, a deploy is the approval). Nothing stops, fails or
slows when a key is missing, expires or is bad.

- `license_show` says `none`, `valid`, `expired` or `bad`, with `licensed`, its `tier`, `expires_at` and
  `grace_until` (14 days past expiry), and with none held, the sources tried and why each was refused. It never shows
  the key, and neither do you.
- rrotor reads the key from `RROTOR_LICENCE` or `GLYPHH_LICENSE_KEY`, from `/data/licence.key` (read again each
  minute: a renewed key needs no restart) or `/etc/rrotor/license.key`, or from the link: a linked local rrotor gets
  the organisation's key from Glyphh's server. So linking (`rrotor.sh link`) is how a local rrotor gets one; never
  ask the person to paste a key into the chat.

### Data: DuckDB, the catalog and the access plan

- **DuckDB.** A program that says `"duck"` keeps one DuckDB database of its own, for aggregating data.
  `duck_tables {program}` lists its tables as the caller is granted them; `duck_query` runs one `SELECT` over them
  (1,000 rows unless `limit` says, 10,000 at most; `truncated` when cut; 60 seconds), and `use: {alias: dataset}`
  reads another granted table or file beside. Claude never writes a program's tables: the program does.
  `E_DUCK_UNDECLARED`: the program names no `duck`.
- **The catalog.** rrotor registers each dataset as the data is made: `duck:<program>/<table>`,
  `file:<program>/files/<path>`, `sqlite:<program>`, `graph:<type>`, `ada:<model>`, each with its kind, owner,
  columns, description, tags, `classification` (0 to 1) and last access. `catalog_list` and `catalog_show` read it;
  `catalog_describe` says what a dataset is (and so who may read it, from the next access). Reading an entry grants
  nothing.
- **The access plan.** Every read and write of a dataset, by a program's `ctx.graph`, `ctx.ada` or `ctx.duck` or a
  caller of the API, passes one plan: grants `{id, to, action, on, columns?, when?, clearance?, note?}` to a
  `program:`, `agent:`, `person:`, `role:` or `key:` principal, `operator` (the local token, which needs a grant like
  anyone) or `*`; `on` a dataset by name or by `{kind, owner, tag}`; `columns` the columns granted; `when` a
  condition proved over the moment (UTC: `hour`, `time` as `hhmm`, `weekday` 0 for Monday, `date`, ...);
  `clearance` the highest classification it reaches (0 unless said). A program is its own data's owner. With no
  grant, `defaults` decide: `deny` for a program's own DuckDB tables, files and SQLite database (the local token
  included), `allow` for the graph and Ada. A refusal is 403 `E_ACCESS_DENIED`, naming the rule that decided.
  `access_set` writes a new version (`grants` replaces the whole list: read `access_show` first and send it back
  whole with the change); `access_check` asks what it would decide, with nothing touched: use it to show the person
  a grant does what they meant. Setting the plan and describing a dataset are the owner's: the local token or a
  signed-in person (a runtime key is `E_FORBIDDEN`). Agree every grant with the person before writing it.
- **Calls between programs** (`ctx.call`) are granted by the plan too, with the action `call`: `{"id":
  "front-asks", "to": "program:front", "action": "call", "on": {"program": "asker", "function": "start"}}` (`on`
  without `function`: any of its functions). Default deny and no owner rule: with no grant a call is refused
  `E_CALL_DENIED`, a program calling its own function included. `access_check` with `action: "call"` and `callee`
  asks without calling.
- **Contracts and discovery.** A program's manifest may say its `contract` (what it is, the datasets it consumes and
  produces; `connection:<name>` is one of its own connections it reads). rrotor writes it into the graph as
  `program/<name>` with `consumes` and `produces` edges, so `programs_list {consumes: "connection:crm"}`,
  `datasets_find` and `lineage` find who reads and makes what. A contract is said, not enforced, and grants nothing.

### Rules on every run

When a run ends, what rrotor observed of it (never what the program says) is checked by proof against the rules:
the `default` ruleset (built in until the owner writes one: within its time, the graph, Ada and DuckDB only as its
manifest names them, nothing refused by the access plan, no undeclared host, a CLI only if it names one) and the
program's own ruleset, named after it. The facts a rule may bind are `status`, `seconds`, `limit_seconds`,
`graph_access`, `graph_reads`, `graph_writes`, `ada_access`, `ada_reads`, `ada_writes`, `duck_access`,
`duck_reads`, `duck_writes`, `publications`, `publications_refused`, `rows_quarantined`, `access_denied`, `agent_datasets`, `agent_classified`, `hosts_allowed`,
`hosts_refused`, `clis_declared`, `cli_calls` and `connections_called`. A broken rule is always an audit event (`rules.broken`) and a
line in the run's log; `on_broken` decides the rest: `record` (built in: the Result stands) or `fail` (the run
ends `failed`, `E_RULES_BROKEN`). `rules_show` reads the rules, the facts and the last runs that broke one;
`rules_set` writes the default's (`name: "default"`) or a program's, what it does not name staying as it was
(`{on_broken}` alone changes only that), refused `E_REASON` when a rule does not read and `E_RULES` when they
cannot all hold; `rules_remove` removes one. A rule is a condition as Python writes one: names, numbers, words in
quotes, comparisons, `and`, `or`, `not`, `implies(a, b)`, `iff(a, b)` (`implies(graph_writes > 0, graph_access ==
'write')`; `agent_classified == 0` keeps classified data from agents).

### Ada models on rrotor

rrotor keeps Ada models itself: a model decides from precedents (cases recorded with their outcomes, in the shape
its spec gives them), with no LLM. These are `mcp__rrotor__ada_*`; the Glyphh connector's `ada_*` tools are Ada
Cloud's. Writing a spec, loading history, backtesting and tuning are the `ada` skill's, and work the same way here.

| Tool | Does |
|---|---|
| `ada_models {model?}` | The models; with `model`, one whole, with its spec |
| `ada_model_create {name, spec}`, `ada_model_delete {model}` | Make one from a spec (`E_SPEC`, with `path`: where it is wrong); delete one with every precedent |
| `ada_record {model, cases}` | Up to 1,000 cases, all or none: `{data, outcome?, outcomes?, ts?}` |
| `ada_decide {model, data, output?, outputs?, include?, clearance?}` | The outcome, its probabilities, the expected cost, `ask` (whether a person should decide) and the precedents it stands on |
| `ada_query {model, data, what?, output?, top?, clearance?}` | Reads without deciding: `what` is `query` (the vote), `probabilities` or `facts` (the fact trees) |
| `ada_grade {model, id, value?, output?}`, `ada_forget {model, id}` | A recorded case given its outcome; one forgotten |
| `ada_learn {model, calibrate?}` | Learns from the graded precedents (ten at least, with two outcomes); `calibrate` the temperature alone |
| `ada_spec {model, spec, note?}`, `ada_settings {model, changes?, note?}`, `ada_versions {model, activate?}` | Each change a version; a spec that changes what stored cases carry re-encodes them in a job (writes wait, `E_BUSY`); `activate` makes a kept version active again |
| `ada_backtest {model, candidates?, holdout?, output?, clearance?}` | Scores the active version and up to ten candidates on held-out precedents, before a change |
| `ada_job {job, cancel?}` | Reads or stops the job a learn, a backtest or a re-encode is (the tools that start one wait up to 20 seconds) |
| `ada_beam {start, hops, ...}` | Chains models, one model's outcome the next one's question |

Each model is a dataset (`ada:<model>`) and passes the access plan. A program asks with `ctx.ada` (`"ada": "read"`
or `"write"`). The `glyphh` SDK and command work against a rrotor with `GLYPHH_ADA_URL` its address and a key that is
`glyphh_ak_` followed by a runtime key (or a local rrotor's token).

From code, the SDKs have the same calls: `from glyphh import Runtime` (Python) or `import { Runtime } from
"@glyphh-ai/glyphh"`, which read the same token file (SDK 6.1.0 and later: `connections`, `test_connection`, `hook`,
`dead`, `replay` and rrotor 1.1.0's `licence`).
