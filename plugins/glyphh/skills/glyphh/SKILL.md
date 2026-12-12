---
name: glyphh
description: Design an architecture for what a person wants to build and keep it as a project in Glyphh, through the Glyphh connector's tools (search, projects, project, project_create, project_update, project_delete, architecture_format). Also governs the build against Glyphh's standards: start from Glyphh's catalogue, keep the design and plan in the project, check in at every step so a person can watch and stop the build, audit the code against the standards, and ask for the Glyphh Verified mark. Use when someone asks to build, plan, audit, review or verify something with Glyphh, to see a project's dashboard, plan or audit, or asks for an architecture for something they want to build ("how should I build this", "how would Timmerman build this", "give me an architecture for ..."), asks to see, change, finish or delete their Glyphh projects, or asks about their Glyphh account, plan or members; and when the Glyphh tools are missing and the person needs to connect.
---

# Glyphh: an architecture for what you want to build

A person says what they want to build. You work out the architecture and keep it in Glyphh as a **project**, where
they see it drawn in 3D on the Glyphh platform (`https://platform.glyphh.ai`: the home is the 3D viewer,
`/projects` lists their org's projects, `/projects/{slug}` shows one).

A project is one architecture the person's org owns: a name, the requirements it answers, a one or two sentence
summary, the architecture document, and a status, `draft` while it is being worked on and `ready` once the
architecture answers the requirements.

Everything goes through the Glyphh connector, the MCP server named `glyphh` at `https://api.glyphh.ai/mcp`. The
person signs in to it once; Claude handles the sign-in.

## The tools

| Tool | Arguments | What it does |
| --- | --- | --- |
| `search` | `query`, `limit` (8 unless said, 25 at most) | Finds the tool for what you are about to do, by keyword, best first. The connector has many tools: use it whenever you are not sure which to call |
| `projects` | none | Lists the org's projects: name, slug, summary, status, how many layers and items, and each one's page (`url`). Start here to find a slug |
| `project` | `slug` | Reads one project whole: its requirements and its architecture document |
| `project_create` | `name`, `requirements`, and optionally `summary`, `architecture`, `status` | Makes a project. Answers its `slug` and its `url` |
| `project_update` | `slug`, and any of `name`, `summary`, `requirements`, `architecture`, `status` | Changes a project. What is left out stays as it is. `architecture` replaces the whole document |
| `project_delete` | `slug`, `confirm` | Deletes a project for good. `confirm` must be the slug again |
| `architecture_format` | none | Answers the format of an architecture document, field by field, with an example |
| `architecture_view` | `slug` (optional) | Shows an architecture in the conversation as a 3D world: turn it, ride into a layer, trace a request |
| `architecture_layers` | `slug` (optional) | Shows it as a flat diagram: each layer a band with its zones and items |
| `architecture_sequence` | `slug` (optional) | Shows its traced request as a sequence diagram |

**Showing an architecture.** When the person asks to see, show, view or draw an architecture, call one of the three
view tools: they open Glyphh's own panel in the conversation. Give the project's `slug`, or leave it out for
Glyphh's reference enterprise AI architecture. Never draw the architecture yourself (no diagram of your own, no
artifact) while these tools are there; where the client shows no panel, give the person the project's `url`.

The account is on the same connection:

| Tool | What it does |
| --- | --- |
| `whoami` | Who is signed in: name, email, org and role |
| `plan` | The org's plan: its price, how many projects it may hold, its billing status |
| `usage` | The projects the org holds against its plan's limit |
| `plans` | What each plan costs and includes |
| `upgrade` | Takes `plan` (a plan's name, as `plans` lists it). Subscribes or changes plan; for an org not subscribed yet it answers a Stripe Checkout address to open. Only the org's admin can |
| `billing_portal` | The address of Stripe's billing portal: card, invoices, cancel. Only the org's admin can |
| `members` | The org's members and its open invites |
| `invite` | Takes `email`. Invites someone to the org and answers the link to send them. Only the org's admin can |

Call only tools the connector lists. If you need one that is not above, ask `search`; never guess a name.

## Making an architecture

1. **Get the requirements straight.** Read what the person said and ask only what changes the design: who uses
   it and how many, what data it holds and where that data lives now, what it must connect to, what must not go
   wrong (money, privacy, uptime), what they already run, and what they will not use. Do not ask what you can
   decide yourself and say so. Two or three questions at once, not a questionnaire.
2. **Call `architecture_format`** before you write a document, every time. Write the document exactly to what it
   answers; do not write the format from memory.
3. **Design it as layers, bottom to top.** The first layer in the document is the bottom slab: what everything
   else stands on (the data and the systems that hold it), then what moves and gives meaning to that data, then
   what guards it, then what runs on it, up to what the person touches. Each layer has `zones`, a group of things
   that do the same job, and each zone has `items`, the actual products, services or parts, each with a short
   `about` saying what it does here. Then write the `trace`: one real request followed through the layers, step by
   step, each step with a `title` and a `say`. A trace is what makes an architecture readable to someone new.
   Design from the reference: the `enterprise-ai-architecture` skill in this plugin holds the reference
   architecture (seven layers, the products in each, the rules between layers, a traced request) and the page
   that draws it; read it before you design.
4. **Create the project as a draft** with `project_create`: `name`, and `requirements` in the person's own words
   (at most 20,000 characters). Keep its `slug`.
5. **Fill in the architecture** with `project_update`: `slug`, `architecture`, and a `summary` of one or two
   sentences (at most 500 characters). For a project that already has an architecture, read it with `project`
   first, change that document and send all of it back: an update replaces the document whole and no earlier
   version is kept.
6. **Mark it `ready`** with `project_update` (`status`) once the architecture answers the requirements. Until
   then it stays `draft`.
7. **Give the person the link.** Every answer that names a project carries its `url`, its page on the platform.
   Give them that link, as the tool answered it, so they can open the architecture in the 3D viewer. Do not make
   the address up yourself. Then show it where they are: call `architecture_view` with the project's `slug`.

When you already hold a sound document, `project_create` may carry the `architecture`, the `summary` and
`status` in the one call. The steps above are the default because a draft with the requirements is worth keeping
even if the design takes a few turns.

Say what you decided and why in a few lines beside the link: the layers, the one or two choices that matter, and
what you left out on purpose.

## The blueprint: the rest of what an architect hands over

The layered architecture is the first picture, not the whole design. A project also carries a **blueprint**: the
diagrams and the files that make the design buildable. Write it once the architecture is settled, and never draw
any of it by hand.

| Tool | Arguments | What it does |
| --- | --- | --- |
| `blueprint_format` | none | The blueprint's format, section by section, with an example of each. Call it before writing |
| `blueprint` | `slug` or `catalogue`, `section` (optional) | The blueprint, or one section of it, of a project or a catalogue entry |
| `artifacts` | `slug` or `catalogue` | The files a blueprint carries: path, kind, size |
| `artifact` | `slug` or `catalogue`, `path` | One file's content |
| `components_view` | `slug` or `catalogue` | Shows the component diagram: the parts and what calls what |
| `infrastructure_view` | `slug` or `catalogue` | Shows where it runs: regions, networks, machines, data stores |
| `data_model_view` | `slug` or `catalogue` | Shows the entities, their fields and relations |
| `sequences_view` | `slug` or `catalogue` | Shows the sequence diagrams |
| `security_view` | `slug` or `catalogue` | Shows the trust boundaries, identities, controls and data classes |
| `payments_view` | `slug` or `catalogue` | Shows how money is taken: products, flows, webhooks |
| `resilience_view` | `slug` or `catalogue` | Shows high availability and disaster recovery: targets, failures, backups, runbook |
| `artifacts_view` | `slug` or `catalogue` | Shows the files |

- **Writing it.** Call `blueprint_format`, then send sections with `project_update` as `blueprint`: each section you
  send replaces that section and the others stay, so write it a section at a time. The sections are components,
  infrastructure, the data model, sequences, security, payments (only where money is taken), resilience, and the
  files that make it runnable (Terraform, Fly, Docker, Compose, CI and the like). Be honest in resilience: say what
  is not redundant and whether a restore has been tried.
- **From the catalogue.** An entry may carry a whole blueprint with its files; a project made with
  `from_catalogue` starts with them. Some entries are part of a paid plan: when a tool answers `E_NOT_IN_PLAN`,
  tell the person the entry is in Glyphh's paid plans and offer `plans`; do not rebuild it from memory.
- **Making it runnable.** When the person wants the build specs in their repository, list the files with
  `artifacts`, read each with `artifact`, and write them to the same paths. Say which values they must fill in.
- **Showing it.** When the person asks for a component, infrastructure, data model, sequence, security, payments or
  HA and DR view, or for the files, call the matching view tool: it opens Glyphh's panel in the conversation.

## A governed build

Glyphh does more than keep the architecture: it governs the build against its standards, and the person watches it
happen on the project's page or in the conversation. Glyphh runs no model. Every judgement is yours, made on this
machine where the code is; Glyphh keeps what you planned, did and found. You check in because that is how the
person sees the build and can stop it; in a repository that follows a lifecycle, git itself goes through Glyphh's
programs (below), and this plugin's hook refuses it by hand.

| Tool | Arguments | What it does |
| --- | --- | --- |
| `catalogue` | `query` (optional) | The architectures Glyphh has designed. Look here first |
| `catalogue_entry` | `id` | One entry whole: what it is for, its architecture, its plan and design where it has them |
| `standards` | `area` (optional) | Glyphh's standards: architecture, security, scalability, resilience, code, testing, ui, ai-pattern, delivery |
| `standard` | `id` | One standard whole: the rule, how to check it in a codebase, the evidence to cite |
| `build_checkin` | `slug`, `doing`, `step` (optional) | Say what you are about to do. Answers `hold` and `next` |
| `plan_step` | `slug`, `step`, `status`, `note` (optional) | Move one step of the plan: `doing`, `done`, `skipped`, `todo` |
| `build_note` | `slug`, `title`, `detail` (optional) | A note on the timeline for the person watching |
| `build_events` | `slug` | The timeline, newest last |
| `repo_connect` | `slug` | Show, in a panel, whether Glyphh's GitHub App can read the repository, and the way to install it; it checks again by itself |
| `repo_access` | `slug` | Whether Glyphh can read the repository now: `can_read`, `reason`, `install_url` |
| `repo_commits`, `repo_tree`, `repo_file` | `slug`, and a `path` for the last two | What is pushed to the project's GitHub repository, read by Glyphh |
| `audit_start` | `slug`, `commit` (optional), `areas` (optional) | Opens an audit and answers the standards to judge and what was planned |
| `audit_finding` | `slug`, `audit`, `standard`, `verdict`, `severity`, `title`, `detail`, `evidence` | One standard judged |
| `audit_finish` | `slug`, `audit`, `summary` | Closes the audit once every standard is judged |
| `audit`, `findings` | `slug` | The latest audit; its findings |
| `finding_update` | `slug`, `id`, `status` | A finding `open`, `accepted` or `fixed` |
| `verification_request`, `verification` | `slug` | Ask Glyphh to verify the build; how the request stands |
| `project_view`, `plan_view`, `audit_view` | `slug` | Show the build's dashboard, plan or audit in the conversation |
| `workplan_view` | `slug` | Show the work plan, watched live: every step, what it waits on, its time and who started it |

The flow:

1. **Start from the catalogue.** Call `catalogue` with a few words on what is being built. When an entry fits, read
   it with `catalogue_entry` and create the project with `project_create` and `from_catalogue` (the entry's `id`):
   it starts with that entry's architecture, plan and design, which you then fit to the requirements. When none
   fits, design it yourself as above.
2. **Design to the standards.** Read `standards` before you write the design. Keep the design in the project
   (`project_update` with `design`, Markdown), and the plan too (`project_update` with `plan`: `phases`, each with
   `steps`, each step with an `id`, a `title`, a `status` and the `standards` it must meet). A step waits on the
   step before it in its phase; when it waits on others (a step in another phase, or two at once), name them in
   `after`, a list of step ids (`[]` waits on nothing). An `after` naming no step, or steps waiting on each other in
   a circle, is refused. Set `repo` to the GitHub repository the build is in ("owner/name").
3. **Connect the repository first.** With a `repo`, the plan's first step is Glyphh's own `connect-repo` ("Connect
   the repository"): Glyphh adds it when the plan lacks it, so leave it in. Treat it as the first step of the build:
   call `repo_connect`, which shows the person a panel with the repository, whether Glyphh's GitHub App can read it
   and an Install on GitHub button (or the way to add the repository to the App, or to link GitHub). The panel
   checks again by itself and says when it is connected; call `repo_access` to see, and carry on once `can_read`
   is true (the step is then done by itself). **Never ask in chat whether the App is installed**, and never offer
   "installed, keep going" choices: the panel is the question. The same rule holds for anything the person must do
   outside Claude that Glyphh can check: show its panel and wait for it there. When `build_checkin`, `plan_step`
   or a read of the repository answers that Glyphh cannot read it (`repo`, `repo_unreadable`,
   `repo_not_reachable`), the next thing to do is `repo_connect`.
4. **Check in while you build.** Call `build_checkin` at the start of every plan step and before anything hard to
   undo (a deploy, a migration, deleting files, a force push). **The person watches the build in Claude:** the
   moment a build starts or resumes (your first `build_checkin`, or the first `plan_step` to `doing`), call
   `workplan_view` so the work plan panel is open in the conversation, and give the person the project's Dashboard
   link once (`watch.dashboard` in the answer). Keep that panel as the place they watch: it refreshes itself, so do
   not open it again after each step. If `build_checkin` answers a `hold`, a person has asked the build
   to stop for review: stop, tell them it is on hold and why, and do nothing more on the project until they lift
   it. Otherwise carry on with `next`. Move steps with `plan_step` as you start and finish them, and leave a
   `build_note` for a decision the person should see or a place where the build differs from the plan.
5. **Audit.** When the build or a phase is done, call `audit_start`. Judge every standard it answers against the
   code on this machine, honestly, citing files and lines as `evidence`; record each with `audit_finding` (a
   `verdict` of `pass`, `partial`, `fail` or `not_applicable`); close with `audit_finish`. Fix what failed, mark it
   with `finding_update`, and audit again. An audit that passes everything without evidence is worth nothing to
   the person: when you are not sure, say `partial` and why.
6. **Glyphh Verified.** Only when the person wants the mark: `verification_request` asks Glyphh's own reviewers to
   verify the build. It needs the `repo` connected, a finished audit, the org's admin, and a plan that includes it.
   A Glyphh reviewer then reads the code through Glyphh's GitHub App and judges every standard; you never verify
   your own build. `verification` says how it stands.

**Showing the build.** When the person asks to see how the build is going, the plan or the audit, call
`project_view`, `plan_view` or `audit_view`: they open Glyphh's own panel in the conversation, live, with a Stop for
review button the person can press. `workplan_view` shows the plan as a live list: every step with its status
(blocked while a step it waits on is not done), what it waits on, its standards, screens verified, open findings,
its time and who started it. Never draw these yourself.

## The lifecycle and its programs

A project follows one **lifecycle**, Glyphh's ADLC (`glyphh/adlc@1.1.0`) unless its org chose another: stages from
requirements through architecture, components, PRD, UX, plan, build, judge and approval to release, each with
the documents it reads and writes, its gates, the programs it allows and the git actions it allows. A repository
that follows one holds `.glyphh/project.json`. In its home repository `.glyphh/` holds everything: Glyphh's defaults
in `.glyphh/glyphh/` (read only and hash locked), the org's own lifecycles and programs, the artifacts and the
release manifests. Every other repository of the project holds only a `project.json` pointing home.

| Tool | Arguments | What it does |
| --- | --- | --- |
| `stage` | `slug` | Where the project is: the stage, what it reads and writes, the programs and git actions it allows, its gates and what each lacks, approvals pending, the hold |
| `stage_advance` | `slug`, `commit` | Gate the current stage at a commit; every gate answered with what it lacks |
| `lifecycles`, `lifecycle` | none; `id`, `version` (optional) | The lifecycles the org can follow, Glyphh's first; one whole |
| `lifecycle_view` | `slug` or `id` | Shows a lifecycle's graph, or the project's place on it, in the conversation |
| `programs`, `program`, `program_view` | none; `id` | The programs, one whole with its code, its graph shown |
| `revisions`, `revision` | `slug`, `type`; `number` | An artifact's revisions; one whole, or two compared |
| `git_history` | `slug` | Branches, commits, pull requests, merges and releases across the project's repositories, by stage and step |
| `project_repos`, `project_repo_add` | `slug`; `repo`, `name` | The project's repositories, the home first; add one |
| `releases`, `release` | `slug`; `version` | The project's releases; one with its tags and deployments |

**Git goes through programs.** In a repository with `.glyphh/project.json`, never run `git commit`, `git push`,
`git merge`, `git tag`, `git rebase` onto the default branch, `gh pr create`, `gh pr merge` or `gh release create`
yourself, and never edit a file in `.glyphh/glyphh/`: the plugin's hook refuses them and names the program to run.
Run the program instead, with `uv`, from the repository's root:

| Program | Run | Does |
| --- | --- | --- |
| start-step | `uv run .glyphh/glyphh/programs/start-step/program.py --step <id>` | The step's branch from the default branch, named as the lifecycle says; the step goes doing |
| commit | `… /commit/program.py --message "…" --files <path> …` (`--artifacts plan` writes an artifact's latest revision first) | Commits only the files named |
| sync | `… /sync/program.py [--push]` | Merges the default branch into the step's branch |
| open-pr | `… /open-pr/program.py --summary "…"` | Pushes and has Glyphh open the pull request |
| stage-advance | `… /stage-advance/program.py` | Gates the stage at the head commit |
| merge | `… /merge/program.py --number <n>` | Glyphh merges, only with every gate passed |
| release | `… /release/program.py` | Glyphh tags each changed repository in order and opens the release manifest |
| glyphh-init, glyphh-update | `uvx glyphh init …`, then `uvx glyphh run glyphh-init`; `uvx glyphh run glyphh-update` | Set up `.glyphh/`; move Glyphh's defaults to the latest, each by pull request |

In a repository that is not the home, run a program by its name: `uvx glyphh run commit …`.
The first program run signs the person in (`uvx glyphh sign-in`, a device code they approve in the browser).

Each program asks Glyphh for a permit before every git action, so it does only what the current stage allows. When
one is refused, it prints `{"error": {"reason", "message"}}`: the message says what to run instead. `held`: a person
stopped the build; stop and tell them. `stage`: the stage does not allow it; call `stage` and do what it lacks, or
move on with `stage_advance`. `branch`: start the step with start-step. `lock`: a file in `.glyphh/glyphh/` was
edited; restore it with glyphh-update, never by hand. Approving a stage and returning it are the person's, on the
platform or in the `lifecycle_view` panel, never yours. A document can be written only in a stage that writes its
type (`E_CONFLICT`, `reason: "stage"`): go back through the lifecycle, not around it.

### Stage standards: run the stage program before advancing

Every stage but the start has a stage standard and one program that governs it, `glyphh/stage-<kind>` (requirements,
architecture, components, prd, ux, plan, build for each plan step, judge, approval, release). Its effective standard
is the stage's base rules, the disciplines, the rules of every pattern the architecture declares (scoped to that
pattern's components) and the org's own. The stage cannot be left without a full run of its program, at the head
commit, that passed: the `stage_standard` gate.

| Tool | Arguments | What it does |
| --- | --- | --- |
| `patterns`, `pattern` | none; `name` | The patterns Glyphh publishes (Postgres, knowledge graph, queue, …), their signatures in the code; one whole |
| `stage_standard` | `slug`, `kind` | The stage's effective standard: every rule, the layer it came from, its params as tightened |
| `stage_program` | `slug`, `run` (optional) | The stage program's last run, or one: each rule's result, the failures worst first, the judges still to run |
| `stage_judge` | `slug`, `kind`, `rule` | The brief for one rule's judge: all the judge may see |
| `stage_judge_done` | `slug`, `kind`, `rule`, `output` | The judge's answer, its citations among it |

1. **Run it** before you advance, after writing the stage's documents into `.glyphh/artifacts/` and committing
   them: `uv run .glyphh/glyphh/programs/stage-<kind>/program.py` (`uvx glyphh run stage-<kind>` outside the home).
   It prints the decision, each failed rule with why, and a line `Run stage_judge for <kind> <rule>` for each
   judge still owed.
2. **Fix the deterministic failures first**: schema, completeness, references, arithmetic, graph, repository. Each
   says what it found and where; change the artifact or the code, not the standard. While fixing, re-run only the
   failed rules with `--only <rule>`; such a run never passes the gate. `uvx glyphh check <standard>#<check>`
   computes one check.
3. **Run each judge as a subagent with the brief only.** For every `Run stage_judge` line: call `stage_judge` for
   the brief, start a fresh subagent (the Task tool) with nothing but that brief, never this conversation, and pass
   its answer, with a citation (an artifact section or a `path:line`, and the words quoted exactly) for every claim,
   to `stage_judge_done`. One judge per rule. A citation that does not check fails the judge.
4. **Run it again in full**, at the head commit, until it passes; then `stage_advance`. The plugin's hook refuses
   `stage_advance` until it has seen a full passing run at the head; Glyphh's gate answers the same. A pattern found
   in the code and not declared fails the build: declare it in the architecture, or remove what added it.

## The UX design: screens the build must match

A project's blueprint carries a `ux` section: the design tokens, the UX decisions settled once for the whole app
(how forms validate, where a modal's buttons go, how lists page), the screens (each a tree of typed parts, never an
image) and the flows between them. Glyphh draws each screen as real HTML and checks the design on every write. **The
built app must match the design, screen by screen. No exceptions.**

| Tool | Arguments | What it does |
| --- | --- | --- |
| `ux_patterns`, `ux_pattern` | `group` or `query`; `id` | Glyphh's design system: each pattern's rules, the options to settle, the acceptance checklist, a working HTML specimen |
| `ux_patterns_view` | `pattern` (optional) | Shows the design system in the conversation |
| `ux_kit` | none | The design system's CSS and tokens |
| `ux_format` | none | How to write the `ux` section, with the parts a screen is made of and an example |
| `ux_decide` | `slug`, `pattern`, `option`, `choice`, `note` (optional) | Settles one UX decision for the whole app |
| `ux_check` | `slug` or `catalogue` | The design checked against the patterns and the project's decisions, every problem listed |
| `ux_view` | `slug` or `catalogue` | Shows the UX map: every screen and the flows between them |
| `ux_screen` | `slug` or `catalogue`, `screen` | The build brief for one screen: its parts, its HTML, the flows in and out, the tokens and decisions, every pattern it uses in full, and the `data-ux` marks the built page must carry |
| `ux_probe` | none | A script to run on the built page in a browser: it outlines what the page carries |
| `ux_verify` | `slug`, `screen`, `outline`, `viewport` | Compares the built page with its design: a match, or every difference |
| `ux_screens` | `slug` | Each screen's build state and whether it matches |

1. **Design before you build UI.** Call `ux_format` and `ux_patterns`, settle the decisions with `ux_decide`, and
   write the screens and flows with `project_update` as the `ux` section of `blueprint`. Fix every problem
   `ux_check` lists. Each plan step that builds UI names the `screens` it builds.
2. **Build one screen at a time.** For each screen of a step, call `ux_screen` and build exactly that: the same
   parts in the same order, the settled decisions, the tokens, every state it lists, and each part's `data-ux`
   mark on the element that renders it.
3. **Prove it matches.** Run the page, run the `ux_probe` script on it, and send its outline to `ux_verify`. Fix
   every difference and verify again. `plan_step` refuses `done` (`E_CONFLICT`, `reason: "unverified"`) until every
   screen of the step matches the current design; a later change to the design means verifying again.

### Design systems

Each org can make its own design systems; Glyphh's is the example every org sees (`glyphh`, read only). A project
follows one, Glyphh's unless it chose another, and `ux_check`, `ux_screen`, `ux_verify` and `plan_step` check its
screens against that system's patterns, tokens and decisions. Give `ux_patterns`, `ux_pattern` and
`ux_patterns_view` a `design_system` to read one of the org's.

| Tool | Arguments | What it does |
| --- | --- | --- |
| `design_systems` | none | The design systems a project can follow, Glyphh's example first |
| `design_system` | `slug` | One whole: its tokens, the decisions it settles, and its library, each pattern Glyphh's, changed or added |
| `design_system_create` | `name`, `summary`, `from_design_system` (optional), `tokens`, `decisions`, `patterns` | Makes one; `from_design_system`: `glyphh` copies the example whole |
| `design_system_update` | `slug`, any of `name`, `summary`, `status`, `tokens`, `decisions`, `patterns`, `remove_patterns` | Changes one; each pattern file sent replaces its own of that id or is added |
| `design_system_delete` | `slug`, `confirm` | Deletes one; its projects follow Glyphh's example again. Only when the person asked |
| `project_design_system` | `project`, `design_system` | Sets the design system a project follows |
| `design_system_view` | `slug` | Shows a design system's patterns in the conversation |

To change a pattern, read its file with `ux_pattern` and `design_system`, change it, and send it in `patterns`.
Give the person the system's `url`.

## Code, stack and pipeline

| Tool | Arguments | What it does |
| --- | --- | --- |
| `stack_format`, `stack` | none; `slug` | The stack and code rules a project settles (framework, language, styling, tests, size limits), and the project's own. Set them with `project_update` as `stack` |
| `code_check` | `slug`, `files` (optional) | Measures the code against the project's limits: file, function and class sizes, nesting, components per file, CSS values outside the tokens, `!important`, inline styles. Worst first, each with its fix |
| `pipeline_scan` | `slug`, `files` (optional) | Reads the GitHub workflows and package manifests: what builds, what ships where, and every risk with its fix |
| `pipeline`, `dependencies` | `slug` | The latest scan; its third-party packages, known vulnerabilities and supply-chain risks |
| `pipeline_risk_update` | `slug`, `risk`, `status`, `reason` | A risk `accepted` (with the reason) or `open` again |
| `pipeline_view`, `dependencies_view` | `slug` | Show the pipeline and the packages in the conversation |

Pass `files` (each `{path, content}`) when Glyphh cannot read the repository itself. After a step that changes code,
run `code_check` and split what is over its limit before going on. After a change to CI, a release or a deploy, run
`pipeline_scan` and fix every critical and high risk before going on.

## Checking a Glyphh Verified badge

`verified_check` takes a badge's `watermark` and answers whether Glyphh made it: `genuine` (with the certificate),
`revoked`, or `forged`.

## What a good document looks like

- Two or three `zones` a layer, four to sixteen `items` a zone. The page lays tiles out by the size of the screen.
- An item's `name` under about 24 characters. Past 28 the write still succeeds and the answer carries a note
  that the name will be small on its tile.
- An item's `id` is unique in the whole document.
- At least one entry in `views`; every view needs at least one item in it. An item with no `in` is in the first
  view only.
- A layer with `split` needs exactly two zones.
- Every step of the `trace` names a layer that exists; a `zone` or `items` it names must exist too.

## When a tool refuses

A refusal is a tool error that carries a code and a message. Say it to the person plainly, then do what fits:

| Refusal | What it means | What to do |
| --- | --- | --- |
| `E_LIMIT` with `limit: "projects"` | The org's plan holds no more projects. Free holds 3, Pro 25, Team and Enterprise have no limit. The answer says `plan`, `used` and `max` | Tell the person. They can delete a project they no longer need, or move to a bigger plan: offer `upgrade` (the org's admin does it). `usage` says where they stand before you try |
| `E_INVALID` with `problems` | The architecture document is not valid (`reason: "architecture"`). Every problem is listed, up to 50, each saying where. Nothing was kept | Fix each problem in the document and send it again. Do not show the person the list unless they ask; just fix it |
| `E_INVALID` with `reason: "no_architecture"` | A project was marked `ready` with no architecture | Write the architecture first, then set `ready` |
| `E_INVALID` with `reason: "confirm"` | `project_delete` came without `confirm` equal to the slug | Only delete when the person asked for exactly that; then send the slug again as `confirm` |
| `E_TOO_LARGE` | The document is past 512 KB as compact JSON. The answer says `bytes` and `max` | Shorten it: fewer items, shorter `about` texts |
| `E_NOT_FOUND` | No project with that slug in the org | Call `projects` and use a slug from it |
| `E_FORBIDDEN` | Not theirs to do: deleting a project is its maker's or the org's admin's; `upgrade`, `billing_portal` and `invite` are the admin's | Say who can |

An argument the tool does not take, or one of the wrong shape, is also `E_INVALID` with `problems`: correct the
call.

## Deleting

`project_delete` removes the project and its architecture for good. Call it only when the person asked to delete
that project, by name. Never to make room under a plan's limit on your own.

## When the tools are missing

The tools above are there only once the person has connected Glyphh and signed in.

- **Claude Code:** this plugin adds the server. Run `/mcp`, pick `glyphh` and sign in; the tools appear when the
  sign-in is done.
- **claude.ai and the Claude apps:** in Settings, Connectors, add a custom connector with the address
  `https://api.glyphh.ai/mcp`, then sign in.

Until then, do not pretend: say the connector is not connected and how to connect it. You can still talk the
design through with the `enterprise-ai-architecture` skill, and keep it as a project once they are connected.
