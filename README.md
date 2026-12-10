# AI Development Team

A coordinated team of AI agents — **PM/Orchestrator, Architect, Designer, Developer,
Reviewer, QA, and DevOps/Integrator** — that take a request from idea to a shippable change.

The same role definitions run two ways:

1. **Claude Code** — as subagents + a `/devteam` command
2. **CrewAI** — as an autonomous Python engine

The office view can talk to real Claude using **your Claude subscription or your API key** — see
[Use your own Claude](#8-use-your-own-claude-plan-or-api-key).

This document explains **how everything works** and **how to install and run it**.

---

## Quick start — after you clone from GitHub

```bash
git clone https://github.com/jp-999/dev-team.git
cd dev-team
```

Then pick how you want to run the team:

**Claude Code** — two ways:
- *Inside this repo:* open the folder in Claude Code. The subagents in `.claude/agents/` and the
  `/devteam` command load automatically — run `/devteam build a URL shortener`.
- *From any project (connect it user‑wide, do this once):*
  ```bash
  python3 scripts/sync_harnesses.py --user
  ```
  This copies the 7 role subagents, the skills, and the `/devteam` command into `~/.claude/`
  (the command is written with *your* clone's absolute path, so it works from anywhere). Start a
  **new** Claude Code session, type `/agents` to see the team, or run `/devteam …`. You can also
  just say *"use the reviewer subagent on these changes"* — roles dispatch via the Task tool.

**CrewAI (autonomous engine)** — needs Python 3.10–3.13 and an LLM API key:
```bash
# macOS/Homebrew example; any Python 3.10–3.13 works
/opt/homebrew/bin/python3.13 -m venv crew/.venv
cd crew && ./.venv/bin/python -m pip install -e . && cp .env.example .env   # then add your key
./.venv/bin/python -m devteam.main "Build a URL shortener"
```

**Office view (optional):** `python3 office/server.py`, then open http://localhost:8011/. To
hook it up to your own Claude (plan or API key), see
[Use your own Claude](#8-use-your-own-claude-plan-or-api-key).

Detailed instructions for each are below.

---

## 1. The idea in one picture

There is **one source of truth** — the role definitions in [`agents/`](agents/) — and two
consumers that both read it. Roles never call each other directly; they coordinate through a
shared **blackboard** of files.

```
                         agents/*.md  (single source of truth)
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
              .claude/agents/          crew/  (CrewAI)
          + /devteam (Claude Code)     autonomous engine
                     └───────────┬───────────┘
                                 ▼
                    .devteam/  (shared blackboard)
          spec · tasks · architecture · design · implementation
          review · qa-report · delivery · state · log
```

Pipeline (full version; the PM scales it down for small changes):

```
request → PM ─┬─► Architect ─┐
              └─► Designer ──┴─► Developer → Reviewer → QA → Integrator → PM (merge) → done
                                   ▲                        │
                                   └──── fix loop (≤3) ◄─────┘
```

See [`workflow/SOP.md`](workflow/SOP.md) for the full pipeline, phases, and gates, and
[`AGENTS.md`](AGENTS.md) for the operating manual that Claude Code reads.

---

## 2. The team

| # | Role | Canonical file | Owns | Writes to blackboard |
|--:|------|----------------|------|----------------------|
| 1 | PM / Orchestrator | `agents/orchestrator-pm.md` | Scope, plan, coordination, merge gate | `spec.md`, `tasks.yaml`, `state.json` |
| 2 | Architect | `agents/architect.md` | Interfaces, data model, decisions | `architecture.md` |
| 3 | Designer (UX) | `agents/designer.md` | Flows, screens, components, tokens | `design.md` |
| 4 | Developer | `agents/developer.md` | Implementation | code + `implementation.md` |
| 5 | Code Reviewer | `agents/reviewer.md` | Correctness, security, quality | `review.md` |
| 6 | QA / Tester | `agents/qa.md` | Tests + acceptance verification | tests + `qa-report.md` |
| 7 | DevOps / Integrator | `agents/integrator.md` | Build, integrate, release readiness | `delivery.md` |

Each role file has YAML frontmatter (`name`, `description`, `goal`, `model`, `tools`,
`reads`, `writes`, `handoff_to`) and a markdown body that is the agent's instructions.

---

## 3. How coordination works

- **Blackboard:** a `.devteam/` directory at the root of the project being built. Templates
  live in [`workflow/blackboard/`](workflow/blackboard/) and are copied into `.devteam/` at
  the start of a run.
- **Handoff protocol:** each role reads its inputs, does one job, writes its artifact, updates
  `state.json` (phase + current owner + gates), and appends one line to `log.md`.
- **Gates:** the PM only advances when the current phase's gate is met (spec testable, plan
  complete, design maps to criteria, build passes, review clean, QA green, cold build +
  smoke OK). Review/QA failures loop back to the developer (max 3 rounds, then escalate).

This is the orchestrator + handoff + shared-state (blackboard) pattern used by mature
multi-agent dev frameworks (MetaGPT, ChatDev, waterfall).

---

## 4. Installation

### 4.1 Prerequisites
- macOS (Apple Silicon) with [Homebrew](https://brew.sh).
- For **Claude Code**: just open this folder — no install needed.
- For the **CrewAI engine**: Python 3.13 (set up below) and an LLM API key.

### 4.2 Python (already done on this machine, documented for reproducibility)

> **Why two versions?** The latest Python is **3.15.2** and is now your default `python3`.
> But **CrewAI requires `Python >=3.10, <3.14`**, so the autonomous engine runs on an
> isolated **3.13** virtualenv. The two never conflict — the venv is self-contained.

What was installed:

```bash
# Latest Python (default) + the version CrewAI supports
brew install python@3.15 python@3.13

# Make Homebrew's Python the default python3 in new shells
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
# open a new terminal, then:
python3 --version          # => Python 3.15.2
```

| Purpose | Version | Location |
|---------|---------|----------|
| Default `python3` (latest) | 3.15.2 | `/opt/homebrew/bin/python3` |
| CrewAI engine (`crew/.venv`) | 3.13.18 | `/opt/homebrew/bin/python3.13` |

### 4.3 CrewAI engine

```bash
cd crew
# Create the venv if it doesn't exist yet:
#   /opt/homebrew/bin/python3.13 -m venv .venv
./.venv/bin/python -m pip install -e .     # installs crewai + the devteam CLI
cp .env.example .env                        # then add your API key (see below)
```

Set your model and key in `crew/.env`:

```ini
DEVTEAM_MODEL=gpt-4o-mini          # or anthropic/claude-sonnet-4-5
OPENAI_API_KEY=sk-...              # key for whichever provider the model uses
```

---

## 5. Usage

### 5.1 Claude Code

**A) Inside this repo.** Open the folder in Claude Code and run:

```
/devteam Build a URL shortener with a web UI
```

The orchestrator delegates each phase to the matching subagent in `.claude/agents/` via the
Task tool. (Or just describe the task and it will act as the orchestrator per `CLAUDE.md`.)

**B) Connect the whole team to Claude Code user‑wide (use it in any project).** Run once:

```bash
python3 scripts/sync_harnesses.py --user
```

This installs, into `~/.claude/` (your logged‑in Claude Code, available everywhere):

- **7 role subagents** → `~/.claude/agents/` — `orchestrator-pm`, `architect`, `designer`,
  `developer`, `reviewer`, `qa`, `integrator`.
- **`/devteam` command** → `~/.claude/commands/devteam.md` — written with this clone's absolute
  path, so it runs the pipeline from any directory.
- **Skills** → `~/.claude/skills/` — adds `ponytail`, `karpathy-coding-guidelines`,
  `systematic-debugging` (any skill you already have, e.g. `graphify`, is left untouched).

Then:

- Start a **new** Claude Code session so it picks up the user‑level agents.
- Type `/agents` to see the team listed, or run `/devteam build a URL shortener`.
- Or ask directly: *"use the reviewer subagent on these changes"* — roles dispatch via the Task tool.
- **Repeatable:** re‑run `python3 scripts/sync_harnesses.py --user` any time you edit a role in
  `agents/` to refresh the user‑level copies.

> Same‑named project‑level agents take precedence inside this repo, so behavior is identical
> whether you're in the repo or elsewhere — no conflicts.

### 5.2 CrewAI (autonomous)

```bash
cd crew
./.venv/bin/python -m devteam.main --plan                    # show the pipeline, no LLM calls
./.venv/bin/python -m devteam.main "Build a URL shortener"   # run the whole team
# or, with the venv active, simply:  devteam "Build a URL shortener"
```

Outputs land in `./.devteam/` — one artifact per role.

---

## 6. Customizing the team

Everything flows from `agents/`. To change a role, add one, or remove one:

1. Edit (or add) a file in [`agents/`](agents/) — keep the frontmatter shape.
2. Regenerate the harness copies:

   ```bash
   python3 scripts/sync_harnesses.py
   ```

   This rewrites `.claude/agents/` and `.claude/skills/`. The CrewAI engine reads `agents/`
   directly, so it needs no regeneration. If you add a role, also add it to the handoff
   graph `DEPENDENCIES` in `crew/devteam/roles.py`.

---

## 7. Repo map

```
agents/                 Canonical role definitions (SOURCE OF TRUTH)
workflow/
  SOP.md                The pipeline every harness follows
  blackboard/           Templates for the shared coordination files
AGENTS.md               Operating manual (Claude Code reads this)
CLAUDE.md               Claude Code entry (imports AGENTS.md)
.claude/
  agents/               Generated Claude Code subagents
  commands/devteam.md   /devteam slash command
crew/                   Autonomous CrewAI engine
  devteam/              roles.py (loader) · crew.py (builder) · main.py (CLI)
  pyproject.toml        Pins Python >=3.10,<3.14 (CrewAI constraint)
  .venv/                Python 3.13 virtualenv
scripts/
  sync_harnesses.py     Regenerates .claude from agents/
                        (add --user to also install into ~/.claude for any project)
```

---

## 8. Use your own Claude (plan or API key)

The office view can send your instructions to real Claude, two ways. Pick one in the chat dock's
**Claude** dropdowns, or set the default in `office/.env`. Nothing is tied to the author's
account: whoever runs it uses **their own** Claude.

| Mode | Uses | Billing | Needs |
|------|------|---------|-------|
| **Subscription** (`subscription`) | Your Claude Pro/Max plan, through the Claude Code CLI (`claude -p`) | Your plan's usage limits | [Claude Code](https://claude.com/claude-code) installed and logged in |
| **API key** (`api`) | The Anthropic API, through the official `anthropic` Python SDK | Per token, on your Console account | `ANTHROPIC_API_KEY` + `pip install anthropic` |

**Models:** `claude-opus-5-5` (default) · `claude-sonnet-5-5` · `claude-haiku-5-5` · `claude-fable-5-2`
(in subscription mode these map to the CLI aliases `opus` / `sonnet` / `haiku` / `fable`, which give
you the latest of that family your plan includes).

**Thinking level (effort):** `low` · `medium` (default) · `high` · `xhigh` · `max`. Higher means
deeper reasoning, slower replies, and more usage. In API mode it is sent as adaptive thinking +
`output_config.effort`; in subscription mode as `claude --effort`.

### 8.1 Set it up after downloading the ZIP (or cloning)

1. Unzip / clone, then open a terminal in the folder.
2. Create your config (git-ignored, so your key never gets committed):
   ```bash
   cp office/.env.example office/.env
   ```
3. Pick **one** mode in `office/.env`:
   - **Your subscription:** keep `CLAUDE_MODE=subscription`, install Claude Code, and log in once:
     ```bash
     claude        # then /login with your Claude Pro/Max account, then exit
     ```
   - **Your API key:** set `CLAUDE_MODE=api` and `ANTHROPIC_API_KEY=sk-ant-...`
     (create a key at https://console.anthropic.com/), then:
     ```bash
     python3 -m pip install anthropic
     ```
4. Optionally set `CLAUDE_MODEL` and `CLAUDE_EFFORT`.
5. Start the office server and open http://localhost:8011/:
   ```bash
   python3 office/server.py
   ```
6. In the chat dock, the three dropdowns show **mode · model · thinking level**. Change them any
   time: your choice is saved in the browser and overrides `office/.env`. Choose
   **Claude: off** to go back to the pure simulation.

**Swapping plans:** to switch accounts, edit `office/.env` (new key / mode) and restart the server,
or for subscription mode run `claude` → `/logout` → `/login` with the other account. In subscription
mode the server removes `ANTHROPIC_API_KEY` from Claude Code's environment, so your plan is used
even when a key is also set. The server listens on `127.0.0.1` only and never serves `.env`.

> Opening `office/index.html` directly (without the server) still works, but Claude is off.

## 9. Office view (local frontend)

A zero-install, pixel-art view of the team as a living office — a real **walled floor plan** with
per-team rooms (each a color-coded section with its own conference room), a shared **All-Hands**,
and a **cafeteria** with appliances. Agents sit at desks with computers, **walk through doorways**
to stand-ups / reviews / the decision council, show live **activity labels** + **ticket keys**,
fly **desk-to-desk envelopes**, and the scene runs a **day↔night** cycle. See [`office/`](office/).

```bash
python3 office/server.py     # then open http://localhost:8011/  (Claude replies enabled)
# or simply open office/index.html directly (simulation only)
```

**Instruct the team (chat).** The right panel has an *Instruct the team* box — pick a **person, a
team, or everyone**, type an instruction, and send. Messages **queue** (a priority option jumps
the line); on delivery an envelope flies to each recipient and the instruction becomes their
**active task**, which they work to completion and report back in the activity feed.

**Upskilling (L&D) — automatic every 12 hours.** A Researcher / Training Lead / HR / Compliance
team runs on its own every 12 hours, finds an improvement, and **rolls it out to every squad**
(watch the `L&D · N` counter tick). It runs for real too: an installed launchd job
(`~/Library/LaunchAgents/com.devteam.upskill.plist`) runs `scripts/upskill.py` every 12 h — see
[`workflow/upskilling.md`](workflow/upskilling.md). (Re-install on another machine by copying that
plist from `scripts/` and `launchctl load`-ing it.)

**Knowledge vault (Obsidian).** The team's durable memory lives in `vault/` as an
[Obsidian](https://obsidian.md/)-structured knowledge base — plain Markdown with `[[wikilinks]]`,
`#tags`, backlinks, and a graph. Each 12-hour upskilling cycle adds a linked improvement note, so
the *company brain* grows itself. Open `vault/` in Obsidian (*Open folder as vault*), or run
`python3 scripts/vault_graph.py` for a no-Obsidian `Backlinks.md` + `graph.json`.

It's a local **simulation** today, structured to later bind to the real `.devteam/` blackboard.

## 10. Skills & external tools

Roles pull in reusable skills, vendored in [`skills/`](skills/) and installed into `.claude/skills/`
by `scripts/sync_harnesses.py`:

- **ponytail** (minimal change, no over-engineering) — Developer, Architect, Reviewer
- **systematic-debugging** (root-cause first) — Developer, Reviewer, QA
- **karpathy-coding-guidelines** (think first, stay surgical) — all build/quality roles
- **graphify** (codebase → knowledge graph) — Architect, Developer

Referenced, not vendored: **superpowers** ([obra/superpowers](https://github.com/obra/superpowers)),
the Claude Code skills framework, already present in this machine's plugin cache.

**Optional requirement — only needed to actually run graphify:**

```bash
pip install graphifyy && graphify install
```

See [`skills/README.md`](skills/README.md) for the full catalog and per-harness install.

## 11. Notes & troubleshooting

- **"CrewAI won't install on 3.14/3.15"** — expected. Use the 3.13 venv; that's why it exists.
- **Changing default Python back** — remove the `brew shellenv` line from `~/.zprofile`.
- **No API key?** `--plan` and all the Claude Code flows work without one; only the
  autonomous CrewAI *run* needs a key.
