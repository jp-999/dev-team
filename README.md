# AI Development Team

A coordinated team of AI agents — **PM/Orchestrator, Architect, Designer, Developer,
Reviewer, QA, and DevOps/Integrator** — that take a request from idea to a shippable change.

The same role definitions run three ways:

1. **Claude Code** — as subagents + a `/devteam` command
2. **Hermes Agent** — as skills (`devteam-<role>` + a `devteam` pipeline skill), so the team can
   run on ChatGPT, Grok, Gemini and other models
3. **CrewAI** — as an autonomous Python engine

The office view can talk to real models using **your own plans or API keys** (Claude, ChatGPT,
Grok, Gemini, …), with automatic fallbacks — see
[Use your own AI](#8-use-your-own-ai-claude-chatgpt-grok-gemini-plan-or-api-key).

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

**Hermes Agent** — [install it](https://github.com/nousresearch/hermes-agent), sign in with
`hermes model`, then in this repo:
```bash
hermes skills trust      # once: lets Hermes load the team's skills in .hermes/skills/
hermes                   # then ask it to build something, or say "use the devteam skill"
```
Hermes reads `AGENTS.md` automatically. `python3 scripts/sync_harnesses.py --user` also installs
the skills into `~/.hermes/skills/` so the team works from any project.

**CrewAI (autonomous engine)** — needs Python 3.10–3.13 and an LLM API key:
```bash
# macOS/Homebrew example; any Python 3.10–3.13 works
/opt/homebrew/bin/python3.13 -m venv crew/.venv
cd crew && ./.venv/bin/python -m pip install -e . && cp .env.example .env   # then add your key
./.venv/bin/python -m devteam.main "Build a URL shortener"
```

**Office view (optional):** `python3 office/server.py`, then open http://localhost:8011/. To
hook it up to your own Claude / ChatGPT / Grok / Gemini (plan or API key), see
[Use your own AI](#8-use-your-own-ai-claude-chatgpt-grok-gemini-plan-or-api-key).

Detailed instructions for each are below.

---

## 1. The idea in one picture

There is **one source of truth** — the role definitions in [`agents/`](agents/) — and three
consumers that all read it. Roles never call each other directly; they coordinate through a
shared **blackboard** of files.

```
                         agents/*.md  (single source of truth)
                                 │
          ┌──────────────────────┼──────────────────────┐
          ▼                      ▼                      ▼
   .claude/agents/        .hermes/skills/           crew/  (CrewAI)
   + /devteam             (Hermes Agent: ChatGPT,   autonomous engine
   (Claude Code)          Grok, Gemini, …)
          └──────────────────────┼──────────────────────┘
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
[`AGENTS.md`](AGENTS.md) for the operating manual that Claude Code and Hermes Agent read.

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
- For **Hermes Agent**: install it and sign in with `hermes model` (see 5.2 and 8.2).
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

### 5.2 Hermes Agent

Hermes runs the same team on other models (ChatGPT, Grok, Gemini, OpenRouter, …), by plan login
or API key. Install it and sign in (see [8.2](#82-hermes-providers-other-models)), then in this repo:

```bash
hermes skills trust
```
```bash
hermes
```

Hermes loads `AGENTS.md` (the operating manual) on its own. Ask it to build something, or say
*"use the devteam skill to build a URL shortener"*. Each phase loads the matching role skill
(`devteam-architect`, `devteam-developer`, …) from `.hermes/skills/devteam/`. Pick the model with
`hermes model`, or per run with `hermes --provider <id> -m <model>`.

**From any project:** `python3 scripts/sync_harnesses.py --user` also copies the skills into
`~/.hermes/skills/devteam/` (when Hermes is installed), with the `devteam` skill pointing at this
clone's `AGENTS.md` and `workflow/SOP.md`.

### 5.3 CrewAI (autonomous)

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

   This rewrites `.claude/agents/`, `.claude/skills/` and `.hermes/skills/devteam/`. The CrewAI engine reads `agents/`
   directly, so it needs no regeneration. If you add a role, also add it to the handoff
   graph `DEPENDENCIES` in `crew/devteam/roles.py`.

---

## 7. Repo map

```
agents/                 Canonical role definitions (SOURCE OF TRUTH)
workflow/
  SOP.md                The pipeline every harness follows
  blackboard/           Templates for the shared coordination files
AGENTS.md               Operating manual (Claude Code and Hermes Agent read this)
CLAUDE.md               Claude Code entry (imports AGENTS.md)
.claude/
  agents/               Generated Claude Code subagents
  commands/devteam.md   /devteam slash command
.hermes/skills/devteam/ Generated Hermes Agent skills (devteam-<role> + devteam pipeline skill)
office/                 Office view + server.py (Claude plan / API key / Hermes, with fallbacks)
crew/                   Autonomous CrewAI engine
  devteam/              roles.py (loader) · crew.py (builder) · main.py (CLI)
  pyproject.toml        Pins Python >=3.10,<3.14 (CrewAI constraint)
  .venv/                Python 3.13 virtualenv
scripts/
  sync_harnesses.py     Regenerates .claude and .hermes from agents/
                        (add --user to also install into ~/.claude and ~/.hermes for any project)
```

---

## 8. Use your own AI: Claude, ChatGPT, Grok, Gemini (plan or API key)

The office view can send your instructions to real models. Nothing is tied to the author's
account: whoever runs it uses **their own** plans and keys. Pick in the chat dock's dropdowns, or
set the defaults in `office/.env`.

| Mode | Models | Plan (subscription) | API key | Runs through |
|------|--------|---------------------|---------|--------------|
| `subscription` | Claude | Claude Pro / Max | — | Claude Code CLI (`claude -p`) |
| `api` | Claude | — | `ANTHROPIC_API_KEY` | official `anthropic` Python SDK |
| `hermes` | ChatGPT, Grok, Gemini, OpenRouter, Nous, DeepSeek, … | ChatGPT, SuperGrok / X Premium+, Google AI Ultra | each provider's key | [Hermes Agent](https://github.com/nousresearch/hermes-agent) (`hermes -z`) |

**Fallbacks.** If the main choice fails (plan limit hit, not signed in, outage, refusal), the server
tries the next entry in `OFFICE_FALLBACKS`, in order. The default chain is **ChatGPT plan → Grok
plan → Gemini API key**. The feed shows which model answered and why the earlier ones failed.
Untick **fall back to …** in the dock to turn it off for your browser.

### 8.1 Claude models and thinking level

**Models:** `claude-opus-5-5` (default) · `claude-sonnet-5-5` · `claude-haiku-5-5` · `claude-fable-5-2`
(in subscription mode these map to the CLI aliases `opus` / `sonnet` / `haiku` / `fable`, which give
you the latest of that family your plan includes).

**Thinking level (effort):** `low` · `medium` (default) · `high` · `xhigh` · `max`. Higher means
deeper reasoning, slower replies, and more usage. In API mode it is sent as adaptive thinking +
`output_config.effort`; in subscription mode as `claude --effort`.

### 8.2 Hermes providers (other models)

Sign in once with Hermes, by plan or by key, then pick the provider in the dock or in
`OFFICE_HERMES_PROVIDER` / `OFFICE_FALLBACKS`:

| Provider id | What | Sign in (once) | Default model |
|-------------|------|----------------|---------------|
| `openai-codex` | ChatGPT / Codex **plan** | `hermes auth add openai-codex` | `gpt-6-sol` |
| `openai-api` | OpenAI **API key** | `hermes config set OPENAI_API_KEY sk-...` | `gpt-6.2-sol` |
| `xai-oauth` | Grok **plan** (SuperGrok / X Premium+) | `hermes auth add xai-oauth` | `grok-4.6` |
| `xai` | Grok **API key** | `hermes config set XAI_API_KEY ...` | `grok-4.6` |
| `gemini` | Gemini **API key** | `hermes config set GOOGLE_API_KEY ...` | `gemini-3.8-flash` |
| `openrouter` | Any model via OpenRouter (key or login) | `hermes config set OPENROUTER_API_KEY ...` | `openai/gpt-5.5` |
| `default` | Whatever you picked in `hermes model`: Gemini with a **Google AI Ultra** sign-in, Nous Portal, DeepSeek, … | `hermes model` | yours |

- The dock's model box takes any model id the provider offers; leave it empty for the default above.
- Gemini **plan** sign-in through Hermes needs Google AI Ultra (Hermes docs: Google AI Pro is not
  eligible). Sign in with `hermes model` → *Sign in with Google*, then use the `default` provider.
- If xAI reports a model as retired, run `hermes migrate xai` or pick another model in `hermes model`.
- **Thinking level for Hermes** is Hermes' own setting: `hermes model` asks for it, or set
  `agent.reasoning_effort` in `~/.hermes/config.yaml`. The dock's thinking dropdown applies to Claude.
- Hermes also has its own fallback list (`hermes fallback add`), which applies inside each Hermes call.

### 8.3 Set it up after downloading the ZIP (or cloning)

1. Unzip / clone, then open a terminal in the folder.
2. Create your config (git-ignored, so your key never gets committed):
   ```bash
   cp office/.env.example office/.env
   ```
3. Set up the ways you want to use (any or all):
   - **Your Claude subscription:** keep `OFFICE_MODE=subscription`, install Claude Code, and log in once:
     ```bash
     claude        # then /login with your Claude Pro/Max account, then exit
     ```
   - **Your Claude API key:** set `OFFICE_MODE=api` and `ANTHROPIC_API_KEY=sk-ant-...`
     (create a key at https://console.anthropic.com/), then:
     ```bash
     python3 -m pip install anthropic
     ```
   - **ChatGPT / Grok / Gemini (Hermes):** install Hermes Agent (official installer from its README):
     ```bash
     curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
     ```
     Open a new terminal, then sign in to each provider you want (table in 8.2), for example:
     ```bash
     hermes auth add openai-codex
     ```
     ```bash
     hermes auth add xai-oauth
     ```
     Set `OFFICE_MODE=hermes` to make it the main choice, or leave it as a fallback.
4. Optionally set `OFFICE_CLAUDE_MODEL`, `OFFICE_EFFORT`, `OFFICE_HERMES_PROVIDER`,
   `OFFICE_HERMES_MODEL` and `OFFICE_FALLBACKS` (see the comments in `office/.env.example`).
5. Start the office server and open http://localhost:8011/:
   ```bash
   python3 office/server.py
   ```
6. In the chat dock, the dropdowns show **mode · Claude model · thinking level**; in Hermes mode a
   second row shows **provider · model**. Your choice is saved in the browser and overrides
   `office/.env`. Choose **AI off** to go back to the pure simulation.

**Swapping plans:** edit `office/.env` (new key / mode / fallbacks) and restart the server. For Claude
subscription mode run `claude` → `/logout` → `/login` with the other account; for Hermes, sign in
again with `hermes auth add <provider>` or `hermes model`. In Claude subscription mode the server
removes `ANTHROPIC_API_KEY` from Claude Code's environment, so your plan is used even when a key is
also set.

**Safety:** the server listens on `127.0.0.1` only, never serves `.env`, and only answers requests
from the office page itself, so other websites can't use your plans through your browser. The CLIs
run in a temporary folder outside the repo, so a chat reply never starts the dev-team pipeline here.
Check it with `python3 office/test_server.py`.

> Opening `office/index.html` directly (without the server) still works, but replies are simulated.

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
and `.hermes/skills/devteam/` by `scripts/sync_harnesses.py`:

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
- **No API key?** `--plan` and all the Claude Code flows work without one, and Hermes can run on
  plan logins (ChatGPT, Grok); only the autonomous CrewAI *run* needs a key.
- **Office says "Hermes Agent not found"** — install Hermes and open a new terminal so `hermes`
  is on your PATH, then restart `python3 office/server.py`.
