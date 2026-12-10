# AI Development Team

A coordinated team of AI agents — **PM/Orchestrator, Architect, Designer, Developer,
Reviewer, QA, and DevOps/Integrator** — that take a request from idea to a shippable change.

The same role definitions run three ways:

1. **Claude Code** — as subagents + a `/devteam` command
2. **Hermes Agent** — as skills (`devteam-<role>` + a `devteam` pipeline skill), so the team can
   run on ChatGPT, Grok, Gemini and other models
3. **CrewAI** — as a drafts-only Python engine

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
  This copies the 7 delivery roles as `devteam-<role>` subagents, the skills, and the `/devteam`
  command into `~/.claude/` (the command is written with *your* clone's absolute path, so it works
  from anywhere). It never overwrites a file it did not generate, and it prints an `rm` command for
  unprefixed copies left by an older install. Start a **new** Claude Code session, type `/agents` to
  see the team, or run `/devteam …`. You can also just say *"use the devteam-reviewer subagent on
  these changes"* — roles dispatch via the Task tool.

**Hermes Agent** — [install it](https://github.com/nousresearch/hermes-agent), sign in with
`hermes model`, then in this repo:
```bash
hermes skills trust      # once: lets Hermes load the team's skills in .hermes/skills/
hermes                   # then ask it to build something, or say "use the devteam skill"
```
Hermes reads `AGENTS.md` automatically. `python3 scripts/sync_harnesses.py --user` also installs
the `devteam` skill, the 7 delivery-role skills and the shared skills into `~/.hermes/skills/devteam/`
so the team works from any project.

**CrewAI (drafts only: it writes every artifact but runs nothing)** — needs Python 3.10–3.13 and an LLM API key:
```bash
# macOS/Homebrew example; any Python 3.10–3.13 works
/opt/homebrew/bin/python3.13 -m venv crew/.venv
cd crew && ./.venv/bin/python -m pip install -e . && cp .env.example .env   # then add your key
./.venv/bin/python -m devteam.main --blackboard <project>/.devteam "Build a URL shortener"   # <project>: the repo you are building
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
   + /devteam             (Hermes Agent: ChatGPT,   drafts-only engine
   (Claude Code)          Grok, Gemini, …)
          └──────────────────────┼──────────────────────┘
                                 ▼
                    .devteam/  (shared blackboard)
          files and writers: SOP § Blackboard and ownership
```

Pipeline (full tier; the PM scales it down for small changes, but review is never skipped):

```
request → PM ─┬─► Architect ─┐
              └─► Designer ──┴─► Developer → Reviewer → QA → Integrator → PM (merge gate) → human
                                   ▲                        │
                                   └────── fix loop ◄───────┘
```

The fix loop runs up to `state.json.max_revisions` rounds per task (default 3), then the PM
escalates to the human; a human approves every merge. See [`workflow/SOP.md`](workflow/SOP.md)
for the tiers, gates and fix loop, and [`AGENTS.md`](AGENTS.md) for the operating manual that
Claude Code and Hermes Agent read.

---

## 2. The team

| # | Role | Canonical file | Owns | Writes to blackboard |
|--:|------|----------------|------|----------------------|
| 1 | PM / Orchestrator | `agents/orchestrator-pm.md` | Scope, plan, coordination, merge gate | `spec.md`, `tasks.yaml`, `state.json`, `log.md`, `memory.md`, `approvals.md` |
| 2 | Architect | `agents/architect.md` | Interfaces, data model, decisions | `architecture.md` |
| 3 | Designer (UX) | `agents/designer.md` | Flows, screens, components, tokens | `design.md` |
| 4 | Developer | `agents/developer.md` | Implementation | code + unit tests + `implementation.md` |
| 5 | Code Reviewer | `agents/reviewer.md` | Correctness, security, quality | `review.md` |
| 6 | QA / Tester | `agents/qa.md` | Tests + acceptance verification | acceptance tests + `qa-report.md` |
| 7 | DevOps / Integrator | `agents/integrator.md` | Clean-checkout build, smoke test, release readiness | `delivery.md` |

Each role file has one-line YAML frontmatter (`name`, `profile`, `description`, `goal`, `model`,
`track`, `chapter`, `order`, `tools`, `reads`, `writes`, `handoff_to`, optional `skills`) and a
markdown body that is the agent's instructions.

---

## 3. How coordination works

- **Blackboard:** a `.devteam/` directory at the root of the project being built. Templates
  live in [`workflow/blackboard/`](workflow/blackboard/) and are copied into `.devteam/` at
  the start of a run; a finished run is archived to `.devteam/runs/<run_id>/`. Files and their
  single writers: [SOP § Blackboard and ownership](workflow/SOP.md#blackboard-and-ownership).
- **Handoff protocol:** the PM dispatches each role with a DISPATCH packet (architect and designer
  together); the role writes only its own artifact and ends its reply with a HANDOFF block. Only the
  PM writes `state.json`, task status in `tasks.yaml`, `log.md`, `memory.md` and `approvals.md`.
- **Gates:** the PM advances only when the current phase's gate in
  [SOP § Gates](workflow/SOP.md#gates) holds, backed by evidence (command, exit code, commit SHA).
  Review, QA, deliver and merge-rejection failures loop back to the developer, up to
  `state.json.max_revisions` rounds per task (default 3), then the PM escalates to the human.
  A human approves every merge; the PM never merges or pushes.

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
> But **CrewAI requires `Python >=3.10, <3.14`**, so the CrewAI engine runs on an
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
./.venv/bin/python -m pip install -e .     # installs crewai (with the anthropic extra) + the devteam CLI
cp .env.example .env                        # then add your API key (see below)
```

Set your model and key in `crew/.env`:

```ini
DEVTEAM_MODEL=gpt-4o-mini          # or anthropic/claude-sonnet-5-5, or tiers
OPENAI_API_KEY=sk-...              # key for whichever provider the model uses (ANTHROPIC_API_KEY for Claude)
```

OpenAI is built in; Anthropic comes from the `crewai[anthropic]` extra installed above. Gemini needs
`crewai[google-genai]`, Bedrock `crewai[bedrock]`, Azure `crewai[azure-ai-inference]`, and most other
providers `crewai[litellm]` (the error names the extra to install). `tiers` runs each role on its
frontmatter tier (`anthropic/claude-opus-5-5` for opus roles, `anthropic/claude-sonnet-5-5` for the
rest; Opus costs more). Per-role models, tools and skills apply in Claude Code; CrewAI runs every role
on `DEVTEAM_MODEL` unless it is `tiers`.

---

## 5. Usage

### 5.1 Claude Code

**A) Inside this repo.** Open the folder in Claude Code and run:

```
/devteam Build a URL shortener with a web UI
```

The main session acts as the orchestrator (PM) and dispatches each phase to the matching subagent
in `.claude/agents/` via the Task tool. (Or just describe the task: `CLAUDE.md` imports `AGENTS.md`,
whose Orchestration directive applies to the main session only.)

**B) Connect the whole team to Claude Code user‑wide (use it in any project).** Run once:

```bash
python3 scripts/sync_harnesses.py --user
```

This installs, into `~/.claude/` (your logged‑in Claude Code, available everywhere):

- **7 delivery role subagents (`devteam-<role>`)** → `~/.claude/agents/` — `devteam-orchestrator-pm`,
  `devteam-architect`, `devteam-designer`, `devteam-developer`, `devteam-reviewer`, `devteam-qa`,
  `devteam-integrator`. The prefix keeps them apart from your own agents named `reviewer`, `qa` and
  so on. The L&D roles are not installed (researcher, trainer and compliance run only inside the
  upskilling cycle; hr only when a human asks).
- **`/devteam` command** → `~/.claude/commands/devteam.md` — a short pointer to this clone's
  `AGENTS.md` (absolute path), so it runs the pipeline from any directory.
- **Skills** → `~/.claude/skills/` — the skills in `skills/`: `ponytail`,
  `karpathy-coding-guidelines`, `systematic-debugging` and `graphify`.

Every file it writes carries a `devteam:generated` marker line naming its source. It overwrites only
its own files (that marker, or a copy an older devteam install made) and deletes only files with the
marker; anything else at those paths is left alone with `skipped (exists, not generated by devteam)`,
e.g. a `graphify` skill of your own. On later runs it deletes the generated copies of roles or
skills you removed from this repo. If an older install left unprefixed copies
(`~/.claude/agents/reviewer.md`, …), it prints an `rm` command for them: check that they are the old
devteam copies, then run it. Run from a git worktree, it warns that the installed files will point
at that worktree.

Then:

- Start a **new** Claude Code session so it picks up the user‑level agents.
- Type `/agents` to see the team listed, or run `/devteam build a URL shortener`.
- Or ask directly: *"use the devteam-reviewer subagent on these changes"* — without a `.devteam/`
  folder it reviews `git diff` against the default branch.
- **Repeatable:** re‑run `python3 scripts/sync_harnesses.py --user` any time you edit a role in
  `agents/` to refresh the user‑level copies.
- **Drift check:** `python3 scripts/sync_harnesses.py --check` writes nothing and exits 1 if a
  generated file in this repo is out of date with `agents/` or `skills/`.

> Inside this repo the project‑level agents keep their plain names (`reviewer`, `qa`, …) and the
> user‑level copies are named `devteam-<role>`, so neither shadows the other.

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
*"use the devteam skill to build a URL shortener"*. The main agent acts as the PM: developer,
reviewer and qa each run in a fresh subagent loaded with their role skill (`devteam-developer`,
`devteam-reviewer`, `devteam-qa`), so code is never reviewed or tested in the context that wrote it;
architect and designer may be loaded inline (`devteam-architect`, `devteam-designer`). The skills
live in `.hermes/skills/devteam/`. Pick the model with `hermes model`, or per run with
`hermes --provider <id> -m <model>`.

**From any project:** `python3 scripts/sync_harnesses.py --user` also copies the 7 delivery-role
skills and the shared skills into `~/.hermes/skills/devteam/` (when Hermes is installed; otherwise it
prints `Hermes not found at <path>; skipped`), with the `devteam` skill pointing at this clone's
`AGENTS.md`.

### 5.3 CrewAI (drafts only)

CrewAI drafts the whole change (spec, design, code in fenced blocks, review, test plan, delivery plan) but cannot read files or run commands, so build, QA and deliver come back NOT RUN; finish the run in Claude Code or Hermes.

```bash
cd crew
./.venv/bin/python -m devteam.main --plan                    # roles, context and models; no LLM calls
./.venv/bin/python -m devteam.main "Build a URL shortener"   # draft the change with the whole team
# or, with the venv active, simply:  devteam "Build a URL shortener"
```

Outputs land in `.devteam/` under the directory you run from (`crew/.devteam/` after `cd crew`;
pass `--blackboard <project>/.devteam` to draft into a project), one artifact per role. The run ends
at phase `build` with the developer as owner. `--tier trivial|small|full` scales the crew down, and
`--new` archives an unfinished run first. Details: [`crew/README.md`](crew/README.md).

---

## 6. Customizing the team

Everything flows from `agents/`. To change a role, add one, or remove one:

1. Edit (or add) a file in [`agents/`](agents/) — keep the frontmatter shape.
2. Regenerate the harness copies:

   ```bash
   python3 scripts/sync_harnesses.py
   ```

   This rewrites `.claude/agents/`, `.claude/skills/` and `.hermes/skills/devteam/`. The CrewAI engine reads `agents/`
   directly, so it needs no regeneration: each role's `reads:` become its task context (the earlier
   roles whose `writes:` produce those files).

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
  skills/               Generated Claude Code skills (from skills/)
  commands/devteam.md   /devteam slash command (a pointer to AGENTS.md)
.hermes/skills/devteam/ Generated Hermes Agent skills (devteam-<role> + devteam pipeline skill)
office/                 Office view + server.py (Claude plan / API key / Hermes, with fallbacks)
crew/                   CrewAI engine: drafts only (build, QA and deliver come back NOT RUN)
  devteam/              roles.py (loader + the strict frontmatter parser) · crew.py (builder) · main.py (CLI)
  tests/selfcheck.py    Offline self-check (no LLM)
  pyproject.toml        Pins Python >=3.10,<3.14 (CrewAI constraint)
  .venv/                Python 3.13 virtualenv
scripts/
  sync_harnesses.py     Regenerates .claude and .hermes from agents/ and skills/
                        (--check reports drift; --user also installs into ~/.claude and ~/.hermes)
  upskill.py            The upskilling cycle (launchd runs it at 09:00 and 21:00)
  vault_graph.py        Builds vault/graph.json and vault/Backlinks.md from the vault notes
  test_*.py             Offline tests: python3 scripts/test_sync_harnesses.py, scripts/test_upskill.py
```

---

## 8. Use your own AI: Claude, ChatGPT, Grok, Gemini (plan or API key)

The office view can send your instructions to real models. Nothing is tied to the author's
account: whoever runs it uses **their own** plans and keys. Pick under **AI replies** in the side
panel (below *Instruct the team*), or set the defaults in `office/.env`.

| Mode | Models | Plan (subscription) | API key | Runs through |
|------|--------|---------------------|---------|--------------|
| `subscription` | Claude | Claude Pro / Max | — | Claude Code CLI (`claude -p`) |
| `api` | Claude | — | `ANTHROPIC_API_KEY` | official `anthropic` Python SDK |
| `hermes` | ChatGPT, Grok, Gemini, OpenRouter, Nous, DeepSeek, … | ChatGPT, SuperGrok / X Premium+, Google AI Ultra | each provider's key | [Hermes Agent](https://github.com/nousresearch/hermes-agent) (`hermes -z`) |

**Fallbacks.** If the main choice fails (plan limit hit, not signed in, outage, refusal), the server
tries the next entry in `OFFICE_FALLBACKS`, in order. The default chain is **ChatGPT plan → Grok
plan → Gemini API key**. The reply says which model answered and why an earlier one failed.
Untick **Fall back to …** under AI replies to turn it off for your browser.

### 8.1 Claude models and thinking level

**Models:** `claude-opus-5-5` (default) · `claude-sonnet-5-5` · `claude-haiku-5-5` · `claude-fable-5-2`
(in subscription mode these map to the CLI aliases `opus` / `sonnet` / `haiku` / `fable`, which give
you the latest of that family your plan includes).

**Thinking level (effort):** `low` · `medium` (default) · `high` · `xhigh` · `max`. Higher means
deeper reasoning, slower replies, and more usage. In API mode it is sent as adaptive thinking +
`output_config.effort`; in subscription mode as `claude --effort`.

### 8.2 Hermes providers (other models)

Sign in once with Hermes, by plan or by key, then pick the provider under AI replies or in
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

- The Hermes **Model** box takes any model id the provider offers (no spaces; the box turns red
  otherwise); leave it empty for the default above.
- Gemini **plan** sign-in through Hermes needs Google AI Ultra (Hermes docs: Google AI Pro is not
  eligible). Sign in with `hermes model` → *Sign in with Google*, then use the `default` provider.
- If xAI reports a model as retired, run `hermes migrate xai` or pick another model in `hermes model`.
- **Thinking level for Hermes** is Hermes' own setting: `hermes model` asks for it, or set
  `agent.reasoning_effort` in `~/.hermes/config.yaml`. The **Thinking** setting applies to Claude.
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
     (create a key at https://console.anthropic.com/), then install the SDK in a virtualenv
     (Homebrew's `python3` refuses a global `pip install`):
     ```bash
     python3 -m venv .venv && .venv/bin/python -m pip install anthropic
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
   python3 office/server.py      # with a Claude API key: .venv/bin/python office/server.py
   ```
6. Under **Instruct the team**, open **AI replies** to choose **Replies from · Model · Thinking**
   (in Hermes mode: **Replies from · Provider · Model**). Choices that bill per message say
   "(billed)", and modes the server can't use are marked (no CLI, no key, no SDK, not installed).
   Your choice is saved in the browser and overrides `office/.env`. Choose **Off (no replies)** to go
   back to the pure simulation.

**Swapping plans:** edit `office/.env` (new key / fallbacks) and restart the server. A mode, model or
provider saved under **AI replies** wins over `office/.env` (changing any AI-replies setting saves all
of them), so pick the new mode there. For Claude subscription mode run `claude` → `/logout` →
`/login` with the other account; for Hermes, sign in again with `hermes auth add <provider>` or
`hermes model`. In Claude subscription mode the server removes `ANTHROPIC_API_KEY` from Claude Code's
environment, so your plan is used even when a key is also set.

**Safety:** the server listens on `127.0.0.1` only, never serves `.env`, and refuses requests from
other websites, so a web page can't use your plans through your browser. Other programs on this
computer can still call it, so don't run it on a machine you share with other users. The CLIs run
in a fresh private folder outside the repo, so a chat reply never starts the dev-team pipeline here,
and Claude runs in safe mode with no tools (Hermes keeps your own Hermes tool settings). Check it
with `python3 office/test_server.py`.

> Opening `office/index.html` directly (without the server) still works, but AI replies are off:
> the team is fully simulated, and the AI replies line says how to turn them on.

## 9. Office view (local frontend)

A zero-install, pixel-art view of the team as a living office — a real **walled floor plan** with
six squad rooms (each tinted in its squad color, with its own stand-up table), a shared **All-Hands**,
and a **cafeteria** with appliances. Agents sit at desks with computers, **walk through doorways**
to stand-ups / reviews / the decision council, show live **activity labels** filled with their progress,
fly **desk-to-desk envelopes**, and the scene runs a **day↔night** cycle. See [`office/`](office/).

```bash
python3 office/server.py     # then open http://localhost:8011/  (Claude replies enabled)
# or simply open office/index.html directly (simulation only)
```

**Instruct the team (chat).** *Instruct the team* sits at the bottom of the side panel (right under
the floor on narrow screens): pick a **squad, a person, or everyone**, type an instruction, and send.
An envelope flies to each recipient and the instruction becomes their **active task**; anyone already
on one of your requests finishes it first, unless you tick **Urgent**, which interrupts it. The status
line shows delivered → replying → the reply, and the feed gets one "wrapped up your request
(simulated)" line per request. **Pause** holds deliveries and AI calls until you press Run.

**Floor controls.** Zoom with − / + / Fit, the + − 0 keys, the wheel or a pinch (drag to pan when
zoomed in, double-click a room to fit it); click or Tab to any person or room to inspect them, Esc to go back.
Simulated council decisions wait for your sign-off under **Approvals** (auto-approved after 2-3
sim-hours if you don't act).

**Upskilling (L&D).** The office's L&D room and its **Improvements** counter are a simulation on
simulated time. The real cycle is `scripts/upskill.py` (see [`workflow/upskilling.md`](workflow/upskilling.md)):
at 09:00 and 21:00, or when you run it, it collects candidate practices from GitHub, Medium and
Hacker News; then, through your Claude plan (`claude -p`, no tools), the Researcher picks at most
one, the Training Lead drafts a one-line change to one delivery role's `## Craft upgrades`, and
Compliance clears or rejects it. A cleared change that passes the script's checks is committed
locally and never pushed (undo: `git revert <sha> && python3 scripts/sync_harnesses.py`). With a
user-wide install, also re-run `python3 scripts/sync_harnesses.py --user` after an upskill commit or
its revert. People/HR runs only when asked. Install the schedule (launchd, macOS) from the repo root:

```bash
sed -e "s#__ROOT__#$PWD#g" -e "s#__HOME__#$HOME#g" scripts/com.devteam.upskill.plist > ~/Library/LaunchAgents/com.devteam.upskill.plist && { launchctl bootout gui/$(id -u)/com.devteam.upskill 2>/dev/null; launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.devteam.upskill.plist; }
```

**Knowledge vault (Obsidian).** The team's durable notes live in `vault/` as an
[Obsidian](https://obsidian.md/)-structured knowledge base — plain Markdown with `[[wikilinks]]`,
`#tags`, backlinks, and a graph. The upskilling script adds one note per cycle under
`vault/improvements/` (status candidate, adopted with its commit SHA, or rejected). Open `vault/` in
Obsidian (*Open folder as vault*), or run `python3 scripts/vault_graph.py` for a no-Obsidian
`Backlinks.md` + `graph.json`.

It's a local **simulation** today, structured to later bind to the real `.devteam/` blackboard.

## 10. Skills & external tools

Roles pull in reusable skills, vendored in [`skills/`](skills/) and installed into `.claude/skills/`
and `.hermes/skills/devteam/` by `scripts/sync_harnesses.py`:

- **ponytail** (minimal change, no over-engineering) — Developer, Architect, Reviewer
- **systematic-debugging** (root-cause first) — Developer, Reviewer, QA
- **karpathy-coding-guidelines** (think first, stay surgical) — Architect, Developer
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
  plan logins (ChatGPT, Grok); only a CrewAI *run* needs a key.
- **Office says "Hermes Agent not found"** — install Hermes and open a new terminal so `hermes`
  is on your PATH, then restart `python3 office/server.py`.
