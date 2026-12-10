# devteam — CrewAI engine (drafts only)

CrewAI drafts the whole change (spec, design, code in fenced blocks, review, test plan, delivery plan) but cannot read files or run commands, so build, QA and deliver come back NOT RUN; finish the run in Claude Code or Hermes.

It runs the seven delivery roles from the repo's `agents/` as a sequential
[CrewAI](https://github.com/crewAIInc/crewAI) crew; the L&D roles never run here. Each role's
markdown body becomes its agent's backstory, each role's `reads:` become its task context (the
earlier roles that produce those files), and its output is written to the first file in its
`writes:`. Which role owns which blackboard file: SOP § Blackboard and ownership in
[`workflow/SOP.md`](../workflow/SOP.md).

## Setup (Python 3.13 — CrewAI does not support 3.14/3.15 yet)

```bash
cd crew
# .venv was created on Python 3.13 during setup. If you need to recreate it:
#   /opt/homebrew/bin/python3.13 -m venv .venv
./.venv/bin/python -m pip install -e .   # crewai with the anthropic extra, plus the devteam CLI
cp .env.example .env                     # then set DEVTEAM_MODEL and its API key
```

## Use

```bash
./.venv/bin/python -m devteam.main --plan                              # roles, context, models; no LLM calls
./.venv/bin/python -m devteam.main "Build a URL shortener"             # draft the change (full tier)
./.venv/bin/python -m devteam.main --tier small "Fix the date parser"  # no designer
```

- `--tier trivial|small|full` (default full; SOP § Tiers): small drops the designer; trivial runs
  only orchestrator-pm, developer and reviewer. Skipped phases get `"skipped"` gates.
- `--blackboard PATH`: default `.devteam` in the directory you run from (after `cd crew` that is
  `crew/.devteam`); pass `<project>/.devteam` to draft into a project's blackboard.
- `--new`: archive an unfinished run on the blackboard and start a new one.
- `--model M`: see Models.

## What a run does

- Starts a run per SOP § Run lifecycle: a finished run on the blackboard moves to `runs/<run_id>/`
  first. An unfinished one (status active, awaiting_approval or escalated) stops with exit 2 unless
  you pass `--new`. CrewAI cannot resume a run.
- Writes each finished role's output to its artifact, also when the crew stops part-way. The PM's
  spec ends with a yaml task block that becomes `tasks.yaml` (`gates.plan` true); without a valid
  block `tasks.yaml` stays the template.
- Logs one line per finished role in `log.md` and ends at phase `build`, `current_owner: developer`,
  status `active`: continue in Claude Code or Hermes to build, review and test for real; the human
  approves and does the merge.
- A QA or deliver `PASS` from these tool-less agents is treated as NOT RUN. The engine never sets the
  review, qa, deliver or merge gates (grill not enforced) and runs no fix loop, human checkpoint or
  retro.

Exit codes: 0 drafts written · 1 the run failed (status `failed`) or an artifact is missing ·
2 CrewAI is not installed, or an unfinished run is on the blackboard · 3 a blocking verdict (review
`CHANGES_REQUESTED`, QA or deliver `FAIL`; the finding lines are printed).

## Models

Every role runs on one model: `--model`, else `DEVTEAM_MODEL`, else `gpt-4o-mini`. OpenAI is built
in; Anthropic models (`anthropic/claude-sonnet-5-5`) come from the `crewai[anthropic]` extra that
`pip install -e .` installs. Gemini needs `crewai[google-genai]`, Bedrock `crewai[bedrock]`, Azure
`crewai[azure-ai-inference]`, and most other providers `crewai[litellm]` (the error names the extra
to install). `DEVTEAM_MODEL=tiers` follows each role's frontmatter `model:` instead: opus roles
(orchestrator-pm and architect today) on `anthropic/claude-opus-5-5`, the rest on
`anthropic/claude-sonnet-5-5`; Opus calls cost more.

Per-role models, tools and skills (frontmatter `model:`, `tools:`, `skills:`) apply in Claude Code.
CrewAI gives its agents no tools, loads no skills, and uses the frontmatter model only with `tiers`.

## Check

```bash
./.venv/bin/python tests/selfcheck.py   # offline: no LLM calls, no network
```

Edit roles in the repo's top-level `agents/` directory — this engine reads them directly.
