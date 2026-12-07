---
name: enterprise-ai-architecture
description: A reference architecture for enterprise AI in seven layers (data, integration and ETL, semantic and context layer, trust layer, models and hosting, agent platforms, frontier labs and harnesses), with the vendors in each layer, an AWS stack and an open-source stack, and an interactive 3D page that draws it. Use when someone asks how an enterprise AI stack fits together, where a product or vendor belongs in it (AI gateway, MCP gateway, semantic layer, agent platform, harness), wants their own company's AI stack mapped or reviewed for gaps, or wants an interactive architecture diagram or page of their stack built.
---

# Enterprise AI architecture

A reference architecture for enterprise AI, from the YouTube channel Bridging Business & Technology
(youtube.com/@crtimmerman) and Glyphh Labs. The live page: https://glyphh-ai.github.io/enterprise-ai-architecture/

It does three jobs:

1. **Explain** how the layers of an enterprise AI stack fit together, and where a product belongs.
2. **Map** a company's own stack onto the layers and say what is missing.
3. **Build** an interactive 3D page of that stack from one JSON file.

## The seven layers

Bottom to top. Each layer stands on the one below.

| # | Layer | What it is for |
| --- | --- | --- |
| 07 | Frontier labs & harnesses | The models, and the harnesses people and agents work in |
| 06 | Agent platforms | Where agents are built, run and managed |
| 05 | Models & hosting | Where models are served, tuned and routed to, and where apps run |
| 04 | Trust layer | Every call is identified, checked, routed and logged: AI gateways, MCP gateways, identity, policy, guardrails, observability |
| 03 | Semantic & context layer | What the data means, in words an agent can use: MCP servers, semantic models, retrieval and memory |
| 02 | Integration & ETL | Side by side: integration acts in systems as things happen, ETL moves data in bulk |
| 01 | Data | Systems of record, and the lake or warehouse that gathers what they know |

Two rules carry most of the reasoning:

- **Nothing above the trust layer reaches anything below it without passing through it.** A model call goes through
  an AI gateway. A tool call goes through an MCP gateway. If a design has an agent calling a model provider or a
  database directly, that is the first gap to name.
- **The semantic layer sits under the trust layer, not beside it.** It holds meaning (what "revenue" is); the trust
  layer decides who may use it.

The full content, every product with one line on what it does and which view it is in, is in
`references/architecture.md`. Read it before answering a question about a specific product or layer. It also holds
the traced request: one question followed down the stack and back, which is the clearest way to explain the whole
thing to someone new.

Product names in this field change monthly. The file carries the date it was checked. When a name matters to the
answer (a purchase, a design decision), verify it is still current before stating it, and say so if you could not.

## Explaining it

Start from the person's question, not from layer 01. Place the thing they asked about in its layer, say what it
does there, then name the layers it touches directly above and below. Use the traced request when they want the
whole picture. Do not recite all seven layers unless asked.

## Mapping a company's stack

1. Ask what they run, layer by layer, starting from data (systems of record, warehouse or lake) and working up.
   People know their data and integration tools best and their trust layer least; expect the gaps there.
2. Write the map as the seven layers with their products in each, and mark each layer **covered**, **partial** or
   **missing**.
3. Name the gaps in order of risk. A missing trust layer with agents already in use comes first. A missing semantic
   layer shows up as agents writing their own SQL and disagreeing about numbers.
4. Where they ask what to add, give the options from the matching zone in `references/architecture.md`, favouring
   what fits what they already run (an AWS shop: the AWS view; a team that self-hosts: the open view).

Stay honest about what you know: you are mapping what they told you, not auditing it.

## Building their page

The page is a static site in `site/`. All of its content comes from `site/architecture.json`; the code never needs
to change. To make a page of someone's own stack:

1. Copy the whole `site/` folder to where they want it (for example `./architecture/`). Do not edit the copy inside
   this skill.
2. Rewrite `architecture.json` in the copy: their layers, zones, products, views and traced request. The format is
   in `references/schema.md`. Keep the seven layers unless they ask otherwise, drop products they do not run, add
   the ones they do. A view can be anything that splits the items: "today" and "target", or one per business unit.
3. Check it: `node scripts/check.mjs <their-site-folder>`. Fix every problem it lists; notes are advice.
4. Logos: a product whose `icon` is already in `icons.json` shows its logo. Any other shows its initials in its
   colour, which looks fine. To add a logo they have the right to use:
   `node scripts/add-icon.mjs <their-site-folder> <slug> <logo.svg or .png>`, then set `"icon": "<slug>"`.
5. Change the words around the scene in `index.html` (title, description, links, the name in the pill). The look is
   in `app.css`.
6. To see it, the folder must be served over http (the page loads its JSON with `fetch`, which a `file://` page
   cannot do). Any static server works; ask before starting one. To publish, any static host works: GitHub Pages,
   Cloudflare Pages, Netlify, an S3 bucket.

The page takes `?view=<id>` to open on a view, and `?reel` to hide the controls and play itself (the ride up the
stack, then the traced request), which is made for recording a short video.

Logos and product names belong to their owners. Keep the line that says so on the page.
