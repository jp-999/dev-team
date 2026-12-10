# AI Development Team

A cross-harness team of role agents — **PM/Orchestrator, Architect, Designer, Developer,
Reviewer, QA, Integrator** — that coordinate through shared files to take a request from
idea to shippable change. The same role definitions run in **Claude Code**, **Hermes Agent**
(ChatGPT, Grok, Gemini and other models), and a drafts-only **CrewAI** engine.

> This file is the operating manual. Claude Code (via `CLAUDE.md`) and Hermes Agent read it automatically.

## How to run it

- **Claude Code** — run `/devteam <what to build>`, or just ask; the orchestrator delegates
  to the subagents in `.claude/agents/` via the Task tool.
  To use the team from **any** project, install it user-wide: `python3 scripts/sync_harnesses.py --user`
  (copies the 7 delivery roles as `devteam-<role>` subagents, the skills and the `/devteam` command into `~/.claude/`).
- **Hermes Agent** — run `hermes` in this repo and ask it to build something, or say *"use the
  devteam skill"*. The roles are Hermes skills in `.hermes/skills/devteam/` (`devteam-<role>`,
  plus a `devteam` skill that runs the pipeline); run `hermes skills trust` once so Hermes loads
  them. `python3 scripts/sync_harnesses.py --user` also installs the delivery-role and shared skills
  into `~/.hermes/skills/devteam/`.
- **CrewAI (drafts only)** — `cd crew && ./.venv/bin/python -m devteam.main --blackboard <project>/.devteam "<what to build>"`.
  CrewAI drafts the whole change (spec, design, code in fenced blocks, review, test plan, delivery plan) but cannot read files or run commands, so build, QA and deliver come back NOT RUN; finish the run in Claude Code or Hermes.

All three read the **same** role definitions in [`agents/`](agents/) and follow
[`workflow/SOP.md`](workflow/SOP.md); SOP § Harness conformance lists what each one implements.

## The team

| Order | Role | File | Owns |
|------:|------|------|------|
| 1 | PM / Orchestrator | `agents/orchestrator-pm.md` | Spec, plan, coordination, merge gate |
| 2 | Architect | `agents/architect.md` | Interfaces, data model, tech decisions |
| 3 | Designer (UX) | `agents/designer.md` | Flows, screens, components, tokens |
| 4 | Developer | `agents/developer.md` | Implementation |
| 5 | Code Reviewer | `agents/reviewer.md` | Correctness, security, quality |
| 6 | QA / Tester | `agents/qa.md` | Tests + acceptance verification |
| 7 | DevOps / Integrator | `agents/integrator.md` | Clean-checkout build, smoke test, release readiness |

Plus an **Upskilling (L&D)** cycle that improves the delivery roles. `scripts/upskill.py` runs every
12 hours (launchd; see [`workflow/upskilling.md`](workflow/upskilling.md)) or when you run it by hand.
It collects candidate practices from GitHub, Medium and Hacker News; then, through your Claude plan
(`claude -p`, no tools), the **Researcher** picks at most one, the **Training Lead** drafts a one-line
change to one delivery role's `## Craft upgrades`, and **Compliance** clears or rejects it. A cleared
change that passes the script's checks is committed locally and never pushed (`agents/<role>.md` plus
its generated copies; undo with `git revert <sha>`): the one exception to "a human approves every
merge". **People/HR** (`agents/hr.md`) runs only when asked.

## Org model

A run is one squad: the PM and the six delivery roles, with the human as the only approver
(`approvals.md`). Chapters (Product, Design, Architecture, Engineering, Quality, Platform, Enablement)
group the roles by craft in [`workflow/blackboard/chapters.md`](workflow/blackboard/chapters.md);
squads, chapter leads and the leadership council are office-view metaphors only.

## How they coordinate

Roles never call each other. The PM (main session) dispatches each role with a DISPATCH packet;
each role writes only its own artifact in `.devteam/` and returns a HANDOFF block; only the
PM writes `state.json`, task status in `tasks.yaml`, `log.md`, `memory.md` and `approvals.md`. Files,
single writers and templates: SOP § Blackboard and ownership in [`workflow/SOP.md`](workflow/SOP.md).
Read the SOP before acting.

Durable notes live in an [Obsidian](https://obsidian.md/)-structured vault in `vault/`
(`[[wikilinks]]` + `#tags` + a graph). The upskilling script adds one note per cycle under
`vault/improvements/` (status candidate, adopted or rejected). Open it in Obsidian, or run
`python3 scripts/vault_graph.py`.

## Skills

Roles pull in reusable skills in [`skills/`](skills/) (installed into `.claude/skills/` by the
sync script): **ponytail** (minimal change, no over-engineering), **karpathy-coding-guidelines**,
**systematic-debugging**, and **graphify** (codebase → knowledge graph; needs `pip install graphifyy`).
Claude Code subagents preload the skills in their `skills:` frontmatter; CrewAI does not load skills.
The **superpowers** plugin (brainstorming, TDD, verification) is available in Claude Code. See
[`skills/README.md`](skills/README.md).

## Orchestration directive (main session only)

If you were dispatched as a role subagent, or loaded a `devteam-<role>` skill to do one role's job,
ignore this section and follow your role file.

When the user asks the dev team to build, implement, design or fix something (`/devteam`, the
`devteam` skill, or a request in this repo):

1. Act as `orchestrator-pm` (`agents/orchestrator-pm.md`) in the main session; never dispatch it as a subagent.
2. Start or resume the run per SOP § Run lifecycle (seed `.devteam/` from `workflow/blackboard/`).
3. Pick the tier per SOP § Tiers and run only the phases it requires; review is never skipped; on the
   full tier the plan gate includes the reviewer's grill.
4. Dispatch per SOP § Dispatch protocol, architect and designer together. Claude Code: the subagent
   named `<role>` (`devteam-<role>` in a user-level install) via the Task tool. Hermes: developer,
   reviewer and qa each in a fresh subagent loaded with its `devteam-<role>` skill; architect and
   designer may run inline. Never review or test in the context that wrote the code.
5. After each return, read the HANDOFF block and the artifact; only you update `state.json`, task
   status in `tasks.yaml`, `log.md`, `memory.md` and `approvals.md`.
6. Enforce SOP § Gates and § Evidence rule; on a failure run SOP § Fix loop, up to
   `state.json.max_revisions` rounds per task (default 3), then escalate.
7. Stop for the human at SOP § Human checkpoints; `approvals.md` items are never auto-approved,
   whatever `autonomy` says. You never merge or push: at the merge gate file a MERGE entry, report
   what shipped, what was deferred and any assumptions, and stop.

## Repo map

```
agents/              Canonical role definitions (source of truth)
skills/              Reusable skills (ponytail, systematic-debugging, karpathy, graphify)
workflow/SOP.md      The pipeline every harness follows
workflow/blackboard/ Templates for the shared coordination files
.claude/             Generated Claude Code subagents + skills; hand-written /devteam command (a pointer here)
.hermes/skills/      Generated Hermes Agent skills (devteam-<role> + devteam pipeline skill)
crew/                CrewAI engine: drafts only (loads agents/ at runtime)
scripts/             sync_harnesses.py (regenerates .claude/ and .hermes/; --check, --user) · upskill.py (upskilling cycle) · vault_graph.py
```

> Edit roles in **`agents/`** only, then run `python3 scripts/sync_harnesses.py` to
> regenerate the harness-specific copies; `python3 scripts/sync_harnesses.py --check` reports drift.
> `agents/` is the single source of truth.
