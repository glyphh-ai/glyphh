---
name: glyphh
description: Design an architecture for what a person wants to build and keep it as a project in Glyphh, through the Glyphh connector's tools (search, projects, project, project_create, project_update, project_delete, architecture_format). Use when someone asks for an architecture for something they want to build ("how should I build this", "how would Timmerman build this", "give me an architecture for ..."), asks to see, change, finish or delete their Glyphh projects, or asks about their Glyphh account, plan or members; and when the Glyphh tools are missing and the person needs to connect.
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
