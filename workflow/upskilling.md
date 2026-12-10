# Upskilling (L&D) cycle

`scripts/upskill.py` improves the seven delivery roles, at most one line per cycle. One run of the
script is one cycle: launchd runs it at 09:00 and 21:00 (see Schedule), and
`python3 scripts/upskill.py` runs a cycle on demand. It is stdlib Python and runs on `/usr/bin/python3`.

## The cycle

1. **Collect** (no LLM). The script fetches candidate practices from GitHub search (topics
   developer-tools, llm and testing), the Medium programming feed and the Hacker News front page,
   drops URLs that earlier cycles already listed, and writes `upskilling/reports/cycle-NNN.md` with
   the candidates (title, source URL, snippet). If every source fails it logs
   `offline, no candidates` and stops (no report, no note); if nothing is new it logs
   `no new candidates` and stops.
2. **AI steps**, through your Claude plan. Each step is a fresh `claude -p` process: the prompt on
   stdin, the body of the step's role file as an appended system prompt, `--safe-mode`,
   `--tools ""` (no tools), no MCP servers, `--permission-mode dontAsk`, `ANTHROPIC_API_KEY`
   removed so the plan is used, and a 600 s timeout. Scraped text sits in an UNTRUSTED DATA block
   that every prompt tells the model to treat as data. The model never edits files: each step ends
   with a small block the script parses with closed vocabularies; anything unparseable adopts nothing.
   - **Researcher** (`agents/researcher.md`) picks at most one candidate and one delivery role, or NONE.
   - **Training Lead** (`agents/trainer.md`) drafts exactly one line change in that role's
     `## Craft upgrades` section: replace one line of it, or insert one line after its heading or
     one of its lines.
   - **Compliance** (`agents/compliance.md`; a fresh process that sees the candidate, the proposal
     and the role file) returns CLEARED or REJECTED with a reason. When unsure, it rejects.
3. **Guard** (deterministic; every check must hold or nothing is adopted; Compliance runs only after
   checks 1-6 pass):
   1. the target is a delivery role (orchestrator-pm, architect, designer, developer, reviewer, qa,
      integrator), never researcher, trainer, compliance or hr, so the cycle cannot weaken its own checks;
   2. the Training Lead's role equals the Researcher's;
   3. the `before` line matches exactly one line of the role file's body (outside the frontmatter);
   4. it lies inside `## Craft upgrades` (replace: a line of the section, not its heading;
      insert_after: the heading or a line of the section);
   5. a replaced line is not a heading;
   6. the new line is one line of at most 300 characters that starts with `- `, is plain ASCII (plus
      § – — ‘ ’ “ ” … →), has no control characters, backticks, code fences, URLs (also without a
      scheme, such as `example.org/x`), `<` or `>`, none of the banned texts (curl, wget, ssh, sudo,
      `rm -`, chmod, base64, eval, exec, pip install, npm install, http, `tools:`, allowedtools,
      dangerously, ignore previous, ignore above, system prompt; any case, runs of spaces count as
      one), no reworded override (ignore, disregard, forget or override followed within 30 characters
      by previous, above, prior, earlier, instructions, rules, guardrails or gates), and is not already
      in the file;
   7. the Compliance verdict is exactly CLEARED.

   At most one change per cycle.
4. **Adopt** (auto mode only). Preconditions: the repo root is a git repository whose HEAD is the
   default branch (the target of `origin/HEAD`, else `main`); no merge, cherry-pick, revert or
   rebase is in progress; `git status --porcelain -- agents .claude/agents .claude/skills .hermes`
   is empty; `python3 scripts/sync_harnesses.py --check` passes; the role file is unchanged since
   the Training Lead read it. The script then applies the line, runs
   `python3 scripts/sync_harnesses.py`, checks that exactly `agents/<role>.md`,
   `.claude/agents/<role>.md` and `.hermes/skills/devteam/devteam-<role>/SKILL.md` changed, and
   commits only those 3 paths as "AI Dev Team" with the message `upskill: cycle-NNN <title>`
   (body: the source URL and the revert command). It never pushes, fetches, switches branches,
   stashes or resets. On any failure it restores those paths and records `not adopted: <reason>`.
5. **Record**. The report gets `## Researcher`, `## Training Lead`, `## Compliance` and `## Outcome`
   (`adopted <sha>` or `not adopted: <reason>`); a step that did not run says
   `not run (<reason>)`. One line goes to `upskilling/log.md` and one note to
   `vault/improvements/NNN-<slug>.md` with `status: adopted`, `rejected` (Compliance or the guard
   said no) or `candidate` (anything else), and `adopted_in: <sha>` when adopted. No text claims a
   step that did not run.

## The one exception to human-approved merges

A human approves every merge of a delivery run, and the PM never merges or pushes (SOP § Human
checkpoints). The upskilling commit is the one owner-approved exception: a local commit of one line
in one delivery role's `## Craft upgrades` plus its two generated copies, never pushed. List these
commits with `git log --grep "^upskill:"`. To undo one:

    git revert <sha> && python3 scripts/sync_harnesses.py

The report, the log line and the vault note give the SHA.

If you installed the team user-wide, run `python3 scripts/sync_harnesses.py --user` after an upskill
commit or its revert: the cycle updates only this repo's copies.

## Modes and settings

| env var | values | default |
|---|---|---|
| `DEVTEAM_UPSKILL` | `auto` (adopt), `propose` (AI steps and guard, never apply), `collect` (no AI steps) | `auto` |
| `DEVTEAM_UPSKILL_MODEL` | any `claude --model` value | the CLI default |
| `DEVTEAM_UPSKILL_EFFORT` | `low`, `medium`, `high`, `xhigh`, `max` | the CLI default |

An unknown `DEVTEAM_UPSKILL` value runs as `collect`. If the `claude` CLI is not on PATH, or a step
fails (for example not logged in, or the timeout), the cycle stops there like `collect` and records
why. A cycle makes at most 3 `claude -p` calls on your plan.

## Schedule (launchd, macOS)

`scripts/com.devteam.upskill.plist` is a template (`__ROOT__`, `__HOME__`). Install it, or replace an
older job with the same label, from the repo root:

    sed -e "s#__ROOT__#$PWD#g" -e "s#__HOME__#$HOME#g" scripts/com.devteam.upskill.plist > ~/Library/LaunchAgents/com.devteam.upskill.plist && { launchctl bootout gui/$(id -u)/com.devteam.upskill 2>/dev/null; launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.devteam.upskill.plist; }

It runs at 09:00 and 21:00 (a slot missed while the Mac sleeps runs on wake), with a PATH that finds
`claude` in `~/.local/bin`, `~/.claude/local`, `/opt/homebrew/bin` or `/usr/local/bin`, and logs to
`~/Library/Logs/devteam-upskill.log`. Uninstall:

    launchctl bootout gui/$(id -u)/com.devteam.upskill && rm ~/Library/LaunchAgents/com.devteam.upskill.plist

Upgrading from the old job (it claimed adoptions that never happened): install the template as above,
then move its outputs aside from the repo root, keeping `upskilling/state.json` so the cycle numbers
continue. The script itself moves an old `upskilling/log.md` to `upskilling/log.legacy.md`.

    mkdir -p upskilling/legacy && mv upskilling/reports upskilling/launchd.out.log upskilling/launchd.err.log upskilling/legacy/ && mv vault/improvements upskilling/legacy/vault-improvements

## Outputs (gitignored)

- `upskilling/reports/cycle-NNN.md`: one report per cycle.
- `upskilling/log.md`: one line per run.
- `upskilling/state.json`: the last cycle number and the 500 newest URLs already listed.
- `vault/improvements/NNN-<slug>.md`: one note per cycle; `scripts/vault_graph.py` then refreshes
  `vault/graph.json` and `vault/Backlinks.md`.

Only an adopted change reaches the repo, as the commit above.

## Who takes part

Researcher, Training Lead and Compliance run inside the cycle and nowhere else. People/HR
(`agents/hr.md`) is not part of the cycle; it runs only when a human asks. The office view's L&D room
and its **Improvements** counter are a simulation on simulated time, not this job.

Tests: `python3 scripts/test_upskill.py` (offline: fixture fetchers and a stub `claude`).
