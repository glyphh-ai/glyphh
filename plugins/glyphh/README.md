# glyphh

The Glyphh plugin for Claude Code, 4.1.0 (release notes: [CHANGELOG.md](CHANGELOG.md)): your Ada Cloud account, the
Ada skill, your glyphh, the glyphh command, rrotor (your local runtime for programs, CLIs and agents,
with each program's DuckDB, its own Ada models, a data catalog and access plan, rules on every run, reviews by its
admin, and program pages shown inside Claude), pipelines into rrotor's graph (its semantic layer, with reasoning by
proof) and apps on it, what Claude made published to your organisation's rrotor as apps, and the file ledger. Ada
Cloud is Ada as an API that
Glyphh runs: nothing to install or host. It speaks contract 5 of Ada Cloud (Ada versions); a server that speaks a
newer one is said plainly in the panel and by the skill, with how to update the plugin. rrotor is the other way
round: a container you run on your own machine, which hosts your programs, CLIs and apps in a sandbox; it is open
source and complete without a licence, and Glyphh links it to your organisation (sign-ins, the apps catalogue and
the organisation's licence key, which adds only signing in through Glyphh, Glyphh-managed connections and the
catalogue review).

`GLYPHH_RROTOR=0` in Claude Code's environment hides rrotor's parts of the panel (the Apps section,
`/glyphh publish`, `/glyphh link`, `/glyphh host` with the `glyphh_hosting` tool, and the Account section's rrotor row).

```
/plugin marketplace add glyphh-ai/glyphh
/plugin install glyphh@glyphh
```

| Part | What |
|---|---|
| The account (a hooks module, `hooks/register.tsx`) | `/glyphh`: sign in, the account, org, plan and billing panel. Needs `CLAUDE_CODE_ENABLE_FUNCTION_HOOKS=1` (function hooks are early access in Claude Code 2.1) |
| Sign-in from the chat (a skill, [`skills/glyphh-sign-in/SKILL.md`](skills/glyphh-sign-in/SKILL.md)) | Ask Claude *"sign in to Glyphh"*: Claude calls the account mod's `glyphh_login` |
| Ada (a skill, [`skills/ada/SKILL.md`](skills/ada/SKILL.md), with `references/`) | Claude agrees a case with you, writes its spec, loads your history, backtests, tunes and asks Ada models in Ada Cloud, and makes an API key for your code, through the Glyphh connector's `ada_*` tools (`https://api.glyphh.ai/mcp`, which the plugin adds as `glyphh-cloud` in `.mcp.json`; you sign in to it once by OAuth, and a Glyphh connector you already added stands in for it). It says which Ada version a model runs, offers a newer stable with a backtest first (`ada_backtest` with `ada`, then `ada_upgrade` only when you agree, and how to roll back), explains betas, and warns of deprecations |
| The glyphh command (a skill, [`skills/glyphh-cli/SKILL.md`](skills/glyphh-cli/SKILL.md)) | The same Ada work through the shell: `glyphh` from `pip install glyphh`, JSON out, on an API key (`glyphh login` keeps one for the machine, or `GLYPHH_API_KEY`) |
| rrotor (a skill, [`skills/rrotor/SKILL.md`](skills/rrotor/SKILL.md), with `scripts/rrotor.sh`) | Ask Claude *"install rrotor"* (or *"update rrotor"*: `rrotor.sh update` pulls the release this plugin pins, 1.1.0, and makes the container again on its volume; CI holds the script's pin and the panel's to one value): it finds Apple's `container`, OrbStack or Docker, pulls `ghcr.io/glyphh-ai/rrotor` at the version this release pins, runs it as `glyphh-rrotor` on `127.0.0.1:7777` only with the volume `glyphh-rrotor-data` at `/data`, keeps a local token in `~/.glyphh/rrotor/token` (0600; the container holds only its SHA-256), and adds rrotor's MCP server to Claude Code: `claude mcp add --transport http --scope user rrotor http://127.0.0.1:7777/mcp --header "Authorization: Bearer $(cat ~/.glyphh/rrotor/token)"`. Then Claude deploys, calls and schedules programs, asks you at each approval, keeps secrets on the runtime, and runs CLIs through rrotor's tools. It also drives what rrotor 0.11.0 adds: changes that wait for the rrotor's admin (`reviews`, `program_approve`, `program_reject`; `RROTOR_REVIEW`, `RROTOR_ADMIN_KEYS_SHA256`), taking a program out of use and pulling what it wrote (`program_revoke`, `program_restore`, `program_data`, `program_purge`, `program_remove` with `purge`), program and app pages shown in Claude as MCP Apps (`<program>__<function>`, `<app>__open`), each program's DuckDB tables (`duck_tables`, `duck_query`), the data catalog and the access plan (`catalog_*`, `access_*`), the rules every run is held to (`rules_*`), Ada models kept on the rrotor itself (`ada_*`), agent sessions (`agent_start`, `agent_prompt`, `agent_stop`), CLI sign-ins from your phone (`cli_login`), schedules and the cluster (`schedules_list`, `cluster_status`). And what rrotor 1.1.0 adds: connections to outside MCP servers that programs call through rrotor (`connections_list`, `connection_test`; the org's own servers free, Glyphh-managed apps with a licence), the triggers' dead letter (`runs_dead`, `run_replay`) and hooks, the licence (`license_show`), contracts, discovery and lineage (`programs_list` by contract, `datasets_find`, `lineage`) and grants of `call` between programs |
| Pipelines and the graph (a skill, [`skills/rrotor-graph/SKILL.md`](skills/rrotor-graph/SKILL.md)) | Ask Claude *"connect our HubSpot to rrotor"* or *"build a pipeline for ..."*: rrotor (0.4.0) keeps one graph, its semantic layer (nodes, edges and ranked search over the organisation's data). Claude reads what it holds (`graph_schema`), writes a pipeline (a program on a schedule whose manifest says `"graph": "write"`: plain Python that reads the source with a key from the vault and writes records with `ctx.graph.rows`), deploys it, and has you set its key in a form (`secrets_form`: what you type goes to rrotor's vault, never into the chat). Apps Claude publishes then read the graph through their own functions (`graph: "read"`), and Claude answers from it with `graph_search`. Search is by words, not by meaning: no language model runs on rrotor. Rules kept in the graph as `ruleset` nodes are checked by proof (`reason_check`, a solver, no model), and every write is kept under the program that made it, so it can be pulled later |
| Programs and CLIs (a skill, [`skills/rrotor-programs/SKILL.md`](skills/rrotor-programs/SKILL.md)) | How Claude writes a program (`glyphh.json` and `program.py`: inputs, approvals, secrets, schedules, `ctx.db`, declared hosts, a DuckDB database with `ctx.duck`, rrotor's Ada models with `ctx.ada`, an agent with `ctx.agent`, a function's `ui` page shown in Claude with `window.rrotor`; with rrotor 1.1.0, `connections` called with `ctx.connection`, other programs called with `calls` and `ctx.call`, functions run on events with `on` (published, completed, graph, hook) and `retry`, and a `contract`) and a CLI's manifest (`"kind": "cli"`, a pinned install, allow and approval patterns, `login` and `agent`) |
| Publish (a skill, [`skills/publish/SKILL.md`](skills/publish/SKILL.md)) | *"Publish this to my org"*: what Claude made (a Claude Code artifact, a React page, a Markdown document or a Claude Doc, a Mermaid or SVG diagram, a deck or a design exported to PDF or an image, a dashboard) goes to your organisation's rrotor as an app (`"kind": "app"` with a `type`, the rrotor's `app_publish`), any claude.ai connector call or Claude Dashboard chart rewritten into a function the page calls as the viewer, and waits for a reviewer (your admin, or the reviewer groups set in Settings → Auth) in the organisation's catalogue: the platform's Apps page, the connector's `apps` cards in Claude, or the mod's own Apps section (`/glyphh apps`); `/glyphh publish <file>` does the publish from the mod directly |
| Your glyphh (a skill, [`skills/glyphh-memory/SKILL.md`](skills/glyphh-memory/SKILL.md)) | Ask Claude *"build my glyphh"*: it installs the Agentic memory template from Glyphh's template library through the connector (`template_install`), which adds `glyphh_remember`, `glyphh_recall`, `glyphh_personality`, `glyphh_instructions` and `glyphh_forget` to your own connector over Ada models of your own, then keeps what you tell it, your rules and corrections, and the personality it grows with you. Any AI on the Glyphh connector reads the same glyphh |
| The glyphh hooks (command hooks, `hooks/glyphh_context.py`) | Your glyphh in Claude's context: at a session's start your personality and rules, with each prompt what bears on it (`POST /v1/me/glyphh/context` with this install's token). Signed out, with nothing installed or offline, they add nothing |
| The file ledger (command hooks, `hooks/ledger.py`) | What Claude last changed in each file and why, handed back when it reads the file again |

The skills and the ledger work without the variable; without it, sign-in from the chat points you to `/mcp` and the
`glyphh-cloud` connector. The Ada skill works on Ada Cloud's models; rrotor keeps Ada models of its own (its
`mcp__rrotor__ada_*` tools, the rrotor skill), separate from Ada Cloud's.

## Commands

| Command | Does |
|---|---|
| `/glyphh [section]` | The panel: Sign in, Account, Org, Plan, Billing, Apps. Where another command or skill has the name, it is `/glyphh-account` |
| `/glyphh publish <file> [--name n] [--title t] [--description d] [--type t] [--roles a,b]` | One file Claude wrote, a page (`.html`, `.jsx`, `.tsx`), a document (`.md`, `.pdf`), a diagram (`.mmd`, `.svg`) or an image (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`), to the local rrotor (`POST /v1/apps` on `127.0.0.1:7777`, the token from `~/.glyphh/rrotor/token`) as an app awaiting review; the reply says the type, the version, who reviews it and the Open link. The type follows the extension unless `--type` (page, dashboard, doc, diagram, deck, design) says it; a PDF or an image goes as base64; any other file is refused before rrotor is called. The name comes from the title (the page's `<title>` or first heading, else the file's name) when not given; roles default to everyone |
| `/glyphh link` | This machine's rrotor linked to Glyphh: the server issues the local runtime's token to this install (`POST /v1/runtime/local`, rotated each time), rrotor takes it (`PUT /v1/runtime/token` on `127.0.0.1:7777`) and connects out; the reply says when it is online. Linked, it shows on the platform's Runtimes page, its apps reach the organisation's catalogue, and the organisation's people sign in to it with Glyphh. The Account section's **link** does the same |
| `/glyphh host [show]` | Your organisation's Glyphh-hosted rrotor (`GET /v1/hosting/rrotor`: its address, state, size, link and this month's running time) and the hosted plans with their monthly prices from `GET /v1/plans` (Hosted Micro $29.99, Small $99, Standard $199, Performance $399) |
| `/glyphh host create [<slug>] [<size>]` | A hosted rrotor at `https://<slug>.glyphh.app` (the slug left out, the server makes it from the org's name), of size `micro`, `small`, `standard` or `performance` (left out, the size the org's plan sells, else `micro`). **It costs money:** the org moves to that size's paid monthly hosted plan first (`POST /v1/billing/plan` with the card on file; an org not subscribed yet gets Stripe Checkout opened, `POST /v1/billing/checkout`, and runs the command again once it is paid), then the rrotor is made (`POST /v1/hosting/rrotor`), waited for until its `/healthz` answers (up to about 2 minutes), and added to Claude Code as `rrotor-<slug>` (`claude mcp add --transport http --scope user rrotor-<slug> https://<slug>.glyphh.app/mcp`; no token: you sign in through Glyphh at `/mcp`). The org's admin only |
| `/glyphh host resize <size>` | The org moved to that size's hosted plan (prorated) and the machine with it; Fly restarts it |
| `/glyphh host start`, `/glyphh host stop` | Started; stopped (its running time stops counting, its volume is still charged, a request at its address starts it again) |
| `/glyphh host delete <slug>` | Deleted only with its slug typed: its machine, volume and snapshots go (`DELETE /v1/hosting/rrotor?confirm=<slug>`) and `rrotor-<slug>` leaves Claude Code. The plan stays until you change it (`/glyphh billing`) |
| *"host a rrotor"*, *"make a rrotor on Glyphh"* | The same through Claude (the rrotor skill and the mod's `glyphh_hosting` tool), which calls create straight away, says what it will make and its monthly price, and waits for your yes before it creates or resizes (every answer names the exact call to make next), and deletes only with the slug you type |
| `/glyphh signin`, `/glyphh signout` | Sign in by device flow (the code and link are also printed); sign this device out |
| *"sign in to Glyphh"* | The same sign-in from the chat (the `glyphh-sign-in` skill and the mod's `glyphh_login` tool) |

After the plugin adds a command, the desktop app may need **View › Reload** before it recognises it.

## The panel (`/glyphh`)

Signed out, every section shows **Sign in**. The API is the server's (`GLYPHH_SERVER_URL`, default
`https://api.glyphh.ai`); every call but the device flow's and `/v1/plans` carries `Authorization: Bearer <install
token>`. Every section is drawn from one kit (`hooks/glyphh/ui.tsx`) in Claude's own type scale and theme colours:
a title with one line under it, groups under small labels, rows (the thing, a dim line under it, its actions at the
right), fields whose labels line up, chips for a kind or a state, one quiet line for an empty list, the panel's last
word in a bordered note, and tabs as text with the open one in Claude's colour; the terminal gets the same shapes on
one line each.

| Section | Does |
|---|---|
| Sign in | `POST /v1/device/code {name, surface, mod_version, machine_id}`; shows the code and link (opened in the browser pane on the desktop, printed in a terminal); polls `POST /v1/device/token` at `interval`, 5 s slower on `slow_down`, until the token, `expired_token` or `access_denied`. Copy link, Cancel |
| Account | Name (Enter renames), email, sign-in providers (link, unlink), installs (revoke one; revoking this one signs out), this machine's rrotor (its link state from `GET /v1/health`: none installed, not running, not linked, linking, linked as its runtime id; **link** or **link again**; "Update to <version>" with **update** when it is older than the release this plugin pins, which runs the rrotor skill's `rrotor.sh update`), Sign out |
| Org | Name (an admin renames), members and roles (an admin removes, never the admin), invites: send (the link to copy), revoke |
| Plan | The plan and the org's Ada Cloud use this month (`/v1/me`'s `cloud`): precedents held of the plan's, reads of the plan's, the reads past it (metered), and the day the count starts again; the org's models by Ada version (`cloud.ada`, the shape of the Ada host's `GET /v1/ada`): the latest stable, each version's status (a beta labelled, a deprecated one with its end date) and models, and for a deprecated one what happens on that date and what to do; a newer contract than the plugin's 5 is one line saying to update it; every plan by price with its precedents, reads a month and what reads past the month cost (`/v1/plans`'s `cloud`) |
| Billing (admin) | Stripe Checkout for Basic, Pro or Team without a subscription (`POST /v1/billing/checkout`), else a change of plan (`POST /v1/billing/plan`); **Talk to us** for Enterprise (`sales@glyphh.ai`, copied); card and invoices (`POST /v1/billing/portal`). Stripe opens in the browser pane, or as a link in a terminal |
| Apps | What Claude made and published to the organisation's rrotors (`GET /v1/apps?q=&page=&state=&type=`, 24 a page) as cards: title, the type (Page, Dashboard, Doc, Diagram, Deck, Design), the rrotor and version, description, the roles (or Everyone), who published it and when, **Open** (the app at its rrotor, in the browser pane or as a link); a search field, a type filter button cycling All types → Pages → … → Designs, and Previous/Next. A reviewer (`/v1/me`'s `reviewer`) has the views Published, Awaiting review and Rejected, with **Approve**, **Reject** (a reason, asked in the card) and **Retire** (`POST /v1/apps/{id}/approve\|reject\|retire`) |

The plans (members, installs and models unlimited on each; reads are decide, query, probabilities and facts calls,
counted by calendar month, UTC):

| Plan | Price | Precedents | Reads a month | Calls a second | Reads past the month |
|---|---|---|---|---|---|
| Free | $0 | 1,000 | 5,000 | 5 | Refused until the month turns |
| Basic | $20/month | 10,000 | 50,000 | 10 | $1 per 10,000 |
| Pro | $99/month | 100,000 | 1,000,000 | 50 | $1 per 10,000 |
| Team | $299/month | 1,000,000 | 5,000,000 | 200 | $1 per 10,000 |
| Enterprise | By contract | By contract | By contract | By contract | By contract |

Every action ends in one line under the tabs: what it did, or why not. A refusal is `{"error": {code, message,
trace_id}}`; `E_LIMIT` names the limit, the use and the plan that lifts it. A 401 means this install was revoked:
the device signs out.

**Device id.** Each device-code request carries `machine_id`, so a device signing in again reuses its install:
sha256(`"glyphh:" + value`) in hex, the value never sent. The value (`hooks/glyphh/machine.ts`): macOS's IOPlatformUUID, Linux's `/etc/machine-id`, Windows' MachineGuid (or `wmic csproduct get uuid`);
else the default route's MAC; else a random id kept in `~/.glyphh/machine.json`.

## Signing in from the chat

The `glyphh-sign-in` skill has Claude call `glyphh_login`, a tool the account's mod registers and answers itself
(nothing runs on its own). Signed in already, it answers `signed_in` with the email. Otherwise it starts the same
device flow as `/glyphh signin`, opens the approval page in the browser pane, shows the code in the chat and answers
`pending` with the code and link; the mod polls `/v1/device/token` and says when it is signed in. The plugin ships no
local MCP server.

## The file ledger

`~/.glyphh/ledger/ledger.sqlite` (`GLYPHH_HOME` moves `~/.glyphh`), Python's standard library, nothing sent
anywhere. Three command hooks in `hooks/hooks.json`, beside the account's module:

| Hook | Does |
|---|---|
| `PostToolUse` on Edit, Write, MultiEdit (`ledger.py record`) | Records each change with the request it served |
| `PostToolUse` on Read (`ledger.py recall`) | Hands back the file's last three changes as context |
| `UserPromptSubmit` (`ledger.py prompt`) | Lists the files this session changed in its last three turns |

It needs `python3`. Why the last touch of each file: [`benchmarks/session`](../../benchmarks/session) (180 real sessions)
found that is what a turn needs from earlier turns; recency recovers a third to a half of it, a search by the
request a seventh.

## `~/.glyphh`

| File | What |
|---|---|
| `install.json` | `{install_id, token}`, mode 0600, written to a temporary file under `umask 077` and moved into place; the token never on a command line or in a log |
| `machine.json` | `{id}`, the device id, only where no hardware id or MAC can be read |
| `ledger/ledger.sqlite` | The file ledger |

Signing out removes `install.json` (and a `license.json` an older plugin left).

## What it does on your computer

**Where it sends things.** The mod and the glyphh hooks talk to one host, `https://api.glyphh.ai`
(`GLYPHH_SERVER_URL` changes it, for development). The rrotor parts (hidden with `GLYPHH_RROTOR=0`) talk
to `http://127.0.0.1:7777` on your own computer. Nothing else leaves the machine.

| When | What is sent to `api.glyphh.ai` |
|---|---|
| Signing in (`/v1/device/code`, `/v1/device/token`) | The computer's short host name, the surface (desktop or terminal), the plugin's version and `machine_id`, a sha256 hash of this machine's id; the id itself never leaves |
| Using the panel | Your install's token, and the account, org, member, key and billing requests you make there |
| A session's start, signed in (`glyphh_context.py session`) | Your install's token, to fetch your personality and rules |
| Each prompt, signed in (`glyphh_context.py prompt`) | Your install's token and the first 2,000 characters of your prompt, to fetch what your glyphh holds that bears on it; signed out, nothing is sent |

**What it reads to identify the machine.** `machine_id` keys installs by machine, so one computer counts once. It comes
from the hardware id (`ioreg` on macOS, `/etc/machine-id` or `/var/lib/dbus/machine-id` on Linux, the `MachineGuid`
registry value or `wmic csproduct` on Windows), else the primary network interface's MAC, else a random id kept in
`~/.glyphh/machine.json`. Only the hash is sent.

**What it runs.** The mod runs these programs, each with fixed commands, and no others:

| Program | Why |
|---|---|
| `hostname -s` | The name your install shows in your account |
| `/usr/sbin/ioreg`, `reg query`, `wmic csproduct get uuid`, `getmac`, and a fixed `/bin/sh` script calling `route`, `ip` and `ifconfig` | The machine id above |
| `/bin/sh` with a fixed script of `umask`, `mkdir`, `cat`, `chmod` and `mv` | Writes `install.json` with mode 0600; the token goes on stdin, never on a command line |
| `/bin/rm -f` | Removes `install.json` when you sign out |
| `osascript` | On the desktop, clicks View > Show Browser in Claude so the sign-in page can be seen; without Accessibility permission nothing happens |
| `sh skills/rrotor/scripts/rrotor.sh update` | When you press Update on the rrotor row in the Account section |
| `claude mcp add --transport http --scope user rrotor-<slug> https://<slug>.glyphh.app/mcp`, `claude mcp remove --scope user rrotor-<slug>` | When you make your hosted rrotor (`/glyphh host create` or `glyphh_hosting`), and remove it when you delete it: the one change it makes to Claude Code's own settings |

The command hooks run `python3` on `hooks/ledger.py` and `hooks/glyphh_context.py`. The plugin ships no local MCP server
and no built or bundled code: every file is the readable source that runs. `.mcp.json` names one server,
`glyphh-cloud`, the remote Glyphh connector at `https://api.glyphh.ai/mcp`, which runs nothing on your computer: what
you ask of it goes to that address once you have signed in to it by OAuth.

**What it writes.** Only under `~/.glyphh`: the files above and two small logs, `open-log.txt` (whether a page opened)
and `ask-log.txt` (a prompt that could not be submitted). It edits no build, start-up, settings or instructions file, except that making or deleting a hosted rrotor adds or
removes its MCP server through `claude mcp` (above).
It reads its own `plugin.json` for its version and, with rrotor shown, a file you name to publish.

**What it asks of Claude.** The mod calls one tool itself, `preview_start` on Claude's browser pane, to open the Glyphh
sign-in page. If that is refused it submits one prompt asking Claude to open that page in the pane; the prompt holds
that instruction and the page's address, nothing else.

**How it touches tool calls.** The mod registers two tools and answers them itself: `glyphh_login` starts the sign-in
and returns its state; `glyphh_hosting` (with rrotor shown) shows, makes, resizes, starts, stops or deletes the
organisation's hosted rrotor, refusing to create or resize until Claude passes `agreed` (your yes to the price) and to
delete unless `confirm` is its slug. It sees no other tool call. The ledger's `PostToolUse` hooks read
Edit, Write, MultiEdit and Read calls and keep what they record on your computer.

## Run it locally

```bash
CLAUDE_CODE_ENABLE_FUNCTION_HOOKS=1 claude --plugin-dir plugins/glyphh
```

In the Claude desktop app, link the folder into the session's mods folder (`~/.claude/dev-mods/<session id>/glyphh`)
and accept *Enable hot reloading for this session*.

To let the plugin open the sign-in page in the browser pane itself, allow two tools in `~/.claude/settings.json`;
otherwise it asks Claude to open it, a turn slower:

```json
"permissions": {
  "allow": ["mcp__Claude_Browser__preview_start", "mcp__Claude_Browser__tabs_select"]
}
```

## Test

```bash
CLAUDE_CODE_ENABLE_FUNCTION_HOOKS=1 claude plugin validate --strict plugins/glyphh
CLAUDE_CODE_ENABLE_FUNCTION_HOOKS=1 claude plugin test plugins/glyphh
```

`tests/` runs on a fake server (`fake-server.ts`) and a fake host (`fake-host.ts`), no network: the client,
device-flow polling, limit errors, each section's actions, the plan's cloud caps and use, the device id and the panel
through the engine on both surfaces.

## Files

| File | What |
|---|---|
| `hooks/register.tsx` | The hooks module: registers the account |
| `hooks/glyphh/index.tsx` | `/glyphh`, its panel, the session start. The one file holding `$` and the account's atoms; hands the rest a `Host` (`host.ts`) |
| `hooks/glyphh/api.ts` | The API client: base URL, bearer, refusals, `E_LIMIT` |
| `hooks/glyphh/device.ts`, `account.ts`, `identities.ts` | Device-flow sign-in; install.json, `/v1/me`, sign-out, revoked installs; linked providers |
| `hooks/glyphh/home.ts`, `machine.ts` | `~/.glyphh` and the 0600 writer; the device id |
| `hooks/glyphh/actions.ts`, `panel.tsx`, `sections/`, `ui.tsx`, `shape.ts`, `inline.tsx` | What each section does; the panel and its sections; reading the server's answers; the inline sign-in |
| `hooks/glyphh/command.ts`, `open.ts`, `state.ts` | `/glyphh`; opening pages in the browser pane; the panel's note |
| `hooks/glyphh/apps.ts`, `rrotor.ts`, `sections/apps.tsx` | The catalogue's cards, search, type filter, paging and reviews; `/glyphh publish` (the type by extension, binary files as base64); the one call to the local rrotor (`POST /v1/apps`) |
| `hooks/glyphh/link.ts` | This machine's rrotor linked to Glyphh: its health, the token from `POST /v1/runtime/local` handed to `PUT /v1/runtime/token`, the wait for it to connect; `/glyphh link` |
| `skills/` | `ada/SKILL.md` (with `references/spec.md` and `references/tuning.md`), `glyphh-sign-in/SKILL.md`, `glyphh-cli/SKILL.md`, `glyphh-memory/SKILL.md`, `rrotor/SKILL.md` (with `scripts/rrotor.sh`), `rrotor-programs/SKILL.md`, `rrotor-graph/SKILL.md`, `publish/SKILL.md` |
| `hooks/glyphh/hosting.ts` | The organisation's Glyphh-hosted rrotor: `/glyphh host` and the `glyphh_hosting` tool; the hosted plans from `/v1/plans`, the plan change or checkout before it is made, `claude mcp add` of its `/mcp` |
| `hooks/glyphh/shelved.ts` | The switch (`GLYPHH_RROTOR=0`) that hides the panel's rrotor parts |
| `types/index.d.ts` | The account's types and the `$.state` contract |

**`$` stays in its file.** The engine reads a module's source before running it and follows `$` only into functions
declared in the file whose hook received it: passing `$` to an imported function, or reading state through an atom
from another file, is refused at load (`on` may cross files). So every `$` call and atom is in
`hooks/glyphh/index.tsx`, and the rest works on the `Host` interface.
