# Standard Operating Procedure (SOP)

The pipeline every harness follows: Claude Code, Hermes Agent and the CrewAI engine
(SOP § Harness conformance says what each one implements). Every section is binding except the
appendix. The full tier is shown below; SOP § Tiers scales it down.

```
request → PM ─┬─► Architect ─┐
              └─► Designer ──┴─► Developer → Reviewer → QA → Integrator → PM (merge gate) → human
                                   ▲                        │
                                   └────── fix loop ◄───────┘
```

## Principles

- A run is one squad: orchestrator-pm (the PM) and the six delivery roles (architect, designer,
  developer, reviewer, qa, integrator) take one request through one `.devteam/` blackboard.
- Roles never call each other. The PM is the only dispatcher and the only writer of shared state;
  every other role writes only its own artifact (plus the code SOP § Blackboard and ownership allows
  it) and returns a HANDOFF block (SOP § Dispatch protocol).
- The human (`approvals.md`) is the only approver and does the merge; the PM never merges or pushes.
- Squads, chapter leads and the leadership council are office-view metaphors that no harness runs;
  chapters (`chapters.md`) only group the roles by craft.
- Tiers scale the pipeline (SOP § Tiers), but review is never skipped.
- The L&D roles are not part of a run: researcher, trainer and compliance run only in the upskilling
  cycle (`workflow/upskilling.md`); hr runs only when a human asks.

## Blackboard and ownership

All coordination goes through files in `.devteam/` at the root of the project being built. Their
templates live in `workflow/blackboard/`; SOP § Run lifecycle says when they are seeded and archived.
Each file has a single writer:

| file | single writer | read by | template |
|---|---|---|---|
| spec.md | orchestrator-pm | architect, designer, developer, reviewer, qa, integrator | yes |
| tasks.yaml | orchestrator-pm | developer, reviewer | yes |
| architecture.md | architect | orchestrator-pm, developer, reviewer, qa, integrator | yes |
| design.md | designer | orchestrator-pm, developer, qa | yes |
| implementation.md | developer | orchestrator-pm, reviewer, qa, integrator | yes |
| review.md | reviewer | orchestrator-pm, developer, qa | yes |
| qa-report.md | qa | orchestrator-pm, developer, integrator | yes |
| delivery.md | integrator | orchestrator-pm, developer | yes |
| state.json | orchestrator-pm | orchestrator-pm, architect, designer, developer, integrator | yes |
| log.md | orchestrator-pm | orchestrator-pm | yes |
| memory.md | orchestrator-pm (appends HANDOFF learnings and the Retro line) | all 7 delivery roles, hr | yes |
| approvals.md | orchestrator-pm | orchestrator-pm (and the human) | yes |
| chapters.md | orchestrator-pm (only when the human asks) | hr | yes |

The read-by column is each role's `reads:` frontmatter. Code: the developer writes source and unit
tests; qa writes acceptance tests only; the integrator may edit only the version field, the
CHANGELOG entry and delivery.md. In CrewAI runs the engine (`crew/devteam/main.py`) writes
state.json, tasks.yaml and log.md.

`state.json` fields:

| field | values |
|---|---|
| project | the project name; CrewAI never overwrites it |
| run_id | null, or `YYYYMMDD-HHMMSS` (local time at the start of the run) |
| request | null, or the request as one line |
| status | `active` (template), `awaiting_approval`, `escalated`, `done`, `aborted`, `failed` (a CrewAI kickoff error) |
| tier, tier_reason | null, or `trivial`, `small`, `full` and the reason (CrewAI writes `set by --tier`) |
| branch | null, or `devteam/<run_id>-<slug>` (slug: `[a-z0-9-]`, at most 30 characters, from the request) |
| phase | `spec`, `plan`, `design`, `build`, `review`, `qa`, `deliver`, `merge`, `done` (grill is part of plan) |
| current_owner | a delivery role name, or `human` |
| revisions | fix rounds dispatched in this run, all tasks together |
| max_revisions | rounds allowed per task, the first build included (default 3) |
| autonomy | `auto`, `ask` (default), `escalate` (SOP § Human checkpoints) |
| ticket_seq | the last issued DT number; carried into the next run |
| gates.\<g\> | `true`, `false` or `"skipped"`, for g in spec, plan, grill, design, build, review, qa, deliver, merge |
| circuit_breaker.state | `ok`, `steer`, `stop` (SOP § Fix loop) |
| memory, event_log | fixed paths |
| updated_at | null, or the local ISO time (seconds) of the last write |

## Run lifecycle

Run files: spec.md, tasks.yaml, architecture.md, design.md, implementation.md, review.md,
qa-report.md, delivery.md, state.json. Kept across runs: log.md, memory.md, approvals.md,
chapters.md. A blackboard holds a run when state.json has a non-null `run_id` or `updated_at`.

- Start: if `.devteam/` holds a finished run (status `done`, `aborted` or `failed`, or an older
  template with no `status`), move its run files into `.devteam/runs/<run_id>/`
  (`legacy-YYYYMMDD-HHMMSS`, the time of archiving, when `run_id` is null). If it holds an
  unfinished run (`active`, `awaiting_approval`, `escalated`) for a different request, ask the
  human: resume it, or abandon it (status `aborted`, Retro line, then archive it). Then copy every
  template from `workflow/blackboard/` that is missing in `.devteam/` (all of them on a new
  blackboard) and, after an archive, carry the archived `project` and `ticket_seq` over.
- New run: `run_id` = local time as `YYYYMMDD-HHMMSS`; `request` = the request as one line;
  `status` = `active`; `phase` = `spec`.
- Resume (an unfinished run for the same request): state.json says where the run is and log.md
  what happened; before redoing work, re-check the current phase's gate against its artifact and the
  branch head against git.
- Change control: an AC edit after the spec gate resets every later gate to false (logged); a
  contract change during build resets the design gate and re-dispatches the affected tasks.
- Ticket keys: `ticket_seq` is the last issued DT number; increment it before issuing a key. The
  template's tasks are examples to replace.
- CrewAI: the same archive rule; an unfinished run makes it exit 2 unless `--new` (which archives
  that run as it is); it cannot resume.

## Tiers

The PM picks the tier at spec and records `tier` and `tier_reason` in state.json and on the Tier
line of spec.md.

Risk triggers: auth or permissions; money; persisted data, schema or migrations; a public API or
contract change; a new or upgraded dependency; build, deploy or config that reaches production;
security-sensitive input.

| tier | when | phases | gates set "skipped" |
|---|---|---|---|
| trivial | copy, docs or comments only; no behavior change; no trigger; config is never trivial | spec (+ one-task plan) -> build -> review -> merge | grill, design, qa, deliver |
| small | behavior change in one component; no UI; no new or changed contract; at most one trigger | spec -> plan -> design (architect only) -> build -> review -> qa -> deliver only if it ships an artifact -> merge | grill; deliver unless it ships an artifact |
| full | anything else (UI, a new or changed contract, several components, or two or more triggers) | spec -> plan (with grill) -> design (architect + designer) -> build -> review -> qa -> deliver -> merge | none |

- Never skip review.
- The tier may go up at any time (log it; newly required gates become false); going down needs a
  logged reason.
- For a skipped phase the PM sets `gates.<phase> = "skipped"`; the artifact of every role that does
  not run is replaced by `Skipped by orchestrator-pm: <reason>`.
- CrewAI: `--tier trivial|small|full` (default full); trivial runs orchestrator-pm, developer and
  reviewer; small runs every role except the designer.

## Gates

A phase starts only when the previous row's gate is true or "skipped"; architect and designer start together; developer tasks run one at a time, each reviewed before the next starts; qa and deliver run once after the last developer task.

| phase | owner | exit gate (the PM checks it) | evidence | tiers |
|---|---|---|---|---|
| spec | orchestrator-pm | every AC has an id and is Given/When/Then; the tier is chosen with a reason | spec.md, state.json | all |
| plan | orchestrator-pm | every AC is in exactly one developer task's acs; each developer task is a vertical slice reviewable on its own; every task has an owner and depends_on; full tier: every grill question is resolved in spec.md ## Grill | tasks.yaml, spec.md | all (trivial: one task, written with the spec) |
| design | architect, designer (parallel) | every AC maps to a contract (and a flow if UI); every screen's data maps to a contract; architecture.md names the verify command and where acceptance tests live | architecture.md, design.md | small: architect only; full: both |
| build | developer | verify exits 0 at the commit SHA; the full suite passes; new or changed logic has unit tests | implementation.md Verify | all |
| review | reviewer | review.md Verdict APPROVED on git diff base..head; no open blocker or major finding | review.md | all |
| qa | qa | qa-report.md Verdict PASS: every AC has a passing acceptance test at the tested commit | qa-report.md | small, full |
| deliver | integrator | delivery.md Verdict PASS: clean-checkout verify and smoke test pass at the commit; rollback written | delivery.md | full; small only if it ships an artifact |
| merge | orchestrator-pm, then the human | every gate is true or skipped; the Definition of Done is met; no other approval is pending; the human approved the MERGE entry | approvals.md | all |

Build and review are checked for each developer task; `gates.build` and `gates.review` are true only
while every developer task has passed them at its latest round. Each role file's `## Gate` line and
the DISPATCH `gate:` field copy that role's exit-gate cell verbatim (architect and designer: the
design cell).

Grill (full tier, part of plan): the PM dispatches the reviewer (`task: grill`) on spec.md and
tasks.yaml; the reviewer returns a numbered list (unstated assumptions, missing edge cases, steps the
codebase won't support) and never edits spec.md; the PM resolves each item in spec.md ## Grill (AC
changed, or moved to Assumptions) and sets `gates.grill = true`. Other tiers: `"skipped"`.

Verdicts: review.md takes APPROVED or CHANGES_REQUESTED; qa-report.md and delivery.md take PASS,
FAIL or NOT RUN. Each round section holds one `Verdict: <value>` line; rounds are appended, never
overwritten, and the last Verdict line in the file is the current one. `Verdict: PENDING`, any
other value or no Verdict line means no verdict: the gate stays false and the role is re-dispatched
(SOP § Dispatch protocol).

## Definition of Done

The merge gate checks every item:

- Every AC has a passing automated acceptance test at the merge SHA (unless the tier skips qa).
- Every commit up to the merge SHA is covered by an APPROVED review.
- Verify passes from a clean checkout at the merge SHA (unless the tier skips deliver).
- No approvals.md entry is pending except the MERGE entry.
- Deferred ACs are listed with their DT keys in delivery.md, or in the MERGE entry when deliver is skipped.

## Dispatch protocol

The PM dispatches one role at a time (architect and designer together). A dispatch passes only the
DISPATCH packet and the files it lists; these are its first lines:

```text
DISPATCH
role: developer
task: DT-103 (T3) · round 2
tier: small
branch: devteam/20261210-213000-url-shortener · base 1a2b3c4
read: .devteam/spec.md, .devteam/architecture.md, .devteam/tasks.yaml, .devteam/memory.md, .devteam/review.md
gate: verify exits 0 at the commit SHA; the full suite passes; new or changed logic has unit tests
fix: R1-1, R1-3
```

- `task:` the DT key and task id (for the reviewer: the developer task under review) and the round
  that the role's artifact section will carry: the task's round for developer and reviewer, the QA
  run or delivery attempt for qa and integrator, 1 otherwise.
- `read:` the `.devteam/` files the role needs now, taken from its `reads:`
  (SOP § Blackboard and ownership).
- `branch: none` before build; `fix: none` outside a fix round; `gate:` is the role's exit-gate cell
  from SOP § Gates, verbatim.
- Grill: `role: reviewer`, `task: grill`, `gate: return a numbered list of grill questions; do not edit spec.md`.

Architect, designer, developer, reviewer, qa and integrator end every reply with a HANDOFF block;
orchestrator-pm and the L&D roles never do. Their generated role files carry this text:

End every reply with this HANDOFF block (SOP § Dispatch protocol):

```text
HANDOFF
status: done | blocked | needs_approval
artifact: .devteam/<file> | none
next: <suggested role>
needs: none | <missing input> | DT-### <action> <risk>
learnings: none | <up to 3 short items separated by ;>
```

- `status` is one of those three values. `needs_approval` requires `needs: DT-### <action> <risk>`
  (risk low, med or high); the PM files the approvals.md entry (SOP § Human checkpoints).
- `needs:` also carries missing inputs and cross-role questions; the PM answers them or routes them
  to the role that owns the answer. A contract handback to the architect counts as a fix round
  (SOP § Fix loop).
- On each return the PM reads the HANDOFF block and the artifact (its last Verdict line,
  SOP § Gates), appends the `learnings` under the role's section of memory.md, and updates
  state.json, the task's status in tasks.yaml (in_progress when dispatched, done when its gate
  passes, blocked) and log.md.
- An artifact or verdict that is missing or unreadable is re-dispatched once with the error; a
  second failure sets the task to `blocked` and the PM files ESCALATE-n (H3).
- Architect and designer are dispatched together; the design gate is set only after both return.

log.md line: `<ISO time> <DT-### or -> <role> -> <next>: <summary>`, one line, ASCII `->`, local ISO
time in seconds (CrewAI summaries at most 120 characters).

Independence rule: developer, reviewer and qa each run in a fresh context that sees only the DISPATCH packet, the blackboard files it lists and the diff; never review or test in the context that wrote the code. If a harness cannot isolate them, the PM says so in the MERGE entry.

## Evidence rule

Report only what you observed. For each build, test or smoke claim give the exact command, its exit code, the commit SHA and the last 20 lines of output. If you could not run it, write NOT RUN: <reason>. QA cannot return PASS while any AC is NOT RUN. Every verdict names the commit SHA it covers; any commit after the reviewed SHA goes back to the reviewer for that diff only. Before setting the build, qa or deliver gate, the PM re-runs the verify command at that SHA.

## Fix loop

- Triggers (each goes back to the developer): review CHANGES_REQUESTED, QA FAIL, deliver FAIL, or a
  human merge rejection (findings H-n). A contract handback to the architect also counts as a round.
- Attribution: the developer task whose `acs` hold the failing AC; if none fits, the last developer
  task.
- Cap: up to state.json.max_revisions rounds per task (default 3). `round` in tasks.yaml is the
  task's current attempt (1 = the first build). Before dispatching a fix: if
  `round >= state.json.max_revisions`, do not dispatch: set `circuit_breaker.state = "stop"` and
  `status = "escalated"`, file ESCALATE-n and wait (H3). Otherwise set the task to `in_progress`,
  `round += 1`, `revisions += 1`, log it, and DISPATCH with `fix: <finding ids>`.
- Re-entry: every fix -> review (new commits, and every open finding id re-checked) -> QA re-runs the
  full acceptance suite -> deliver (if the tier needs it). When it dispatches a fix, the PM sets
  `gates.build`, `gates.review` and every later gate back to false.
- Steer: the same finding id reopened twice -> `circuit_breaker.state = "steer"`; the PM adds
  guidance or consults the architect before the next round.
- ESCALATE note: DT key, rounds used, open finding ids, a root-cause guess, and the options (a) N
  more rounds (the PM raises `max_revisions` by N), (b) move the open ACs to a new DT key and ship
  the rest, (c) the human takes over, (d) abort and archive.

Finding IDs:

| source | ID | unique within |
|---|---|---|
| review.md | `R<round>-<n>` (R2-1) | that task's sections |
| qa-report.md | `Q<qa run>-<n>` | the file |
| delivery.md | `D<attempt>-<n>` | the file |
| human merge rejection | `H-<n>` | the run |
| grill | `G-<n>` | spec.md ## Grill |

Every QA defect names its AC; the PM maps AC -> developer task through tasks.yaml `acs`.

## Human checkpoints

`state.json.autonomy` decides which checkpoints wait:

| checkpoint | when | autonomy auto | ask (default) | escalate |
|---|---|---|---|---|
| H1 spec sign-off | full tier, after spec | skip; log the assumptions | PM shows ACs + assumptions and waits | waits |
| H2 Always items (approvals.md) | any time | wait | wait | wait |
| H3 escalation | fix-loop cap, breaker stop, task blocked twice | wait | wait | wait |
| H4 merge | merge gate | wait | wait | wait |
| phase boundary | end of every phase | go on | go on | wait for a human OK |

- Nothing on the approvals.md Always list is ever auto-approved, whatever `autonomy` says. Roles ask
  with `status: needs_approval`; only the PM files entries (entry format and IDs:
  `workflow/blackboard/approvals.md`). In chat harnesses the PM asks in chat and records the answer
  in the entry.
- While waiting: `status` is `awaiting_approval` (H1, H2, H4, or a phase boundary under `escalate`)
  or `escalated` (H3) and `current_owner` is `human`; on H2, independent tasks may continue. When
  the human answers H1, H2 or H3, the PM records the decision in the entry and, unless the run is
  aborted, sets `status` back to `active` (and `circuit_breaker.state` to `ok` after H3).
- Merge flow: before the first build the PM creates the branch
  (`git switch -c devteam/<run_id>-<slug>`) and records `state.json.branch`; developers commit on it
  and never push. At the merge gate the PM files MERGE-n (branch, head SHA, DoD checklist,
  assumptions, deferred ACs, any harness that could not isolate review/QA), sets
  `awaiting_approval`, reports and stops. Approved -> `gates.merge = true`, phase `done`, status
  `done`, Retro line, and the PM hands the human the merge command; the human merges. Rejected ->
  findings H-n and a counted fix round. Abort -> status `aborted`, Retro line, archive
  (SOP § Run lifecycle).
- The PM never merges, pushes or opens a PR. The upskilling cycle's automatic local commit
  (`workflow/upskilling.md`) is the only owner-approved exception: a local commit, never pushed.

## Retro

When the run ends (merge approved, or aborted), the PM appends one line under `## Retro` in
memory.md:

`- <run_id> · tier <tier> · rounds <DT-###=n ...> · rework <finding id (cause); ... or none> · caught review=<n> qa=<n> deliver=<n> human=<n> · try: <one process change>`

Example: `- 20261210-213000 · tier small · rounds DT-103=2 DT-104=1 · rework R1-2 (null input unhandled) · caught review=1 qa=1 deliver=0 human=0 · try: developer runs the acceptance tests before review`

`rounds` lists each developer task's final round; `caught` counts the findings each gate raised (R,
Q, D and H ids). The Retro is written once per run and is not a merge-gate item. Every delivery role
reads memory.md before acting, so the next run starts from it.

## Harness conformance

What each harness implements of this SOP:

| SOP section | Claude Code | Hermes Agent | CrewAI |
|---|---|---|---|
| Run lifecycle | PM in the main session | PM in the main agent | archives a finished run; refuses an unfinished one unless --new; cannot resume |
| Tiers | PM picks | PM picks | --tier (default full) |
| Gates | PM checks every row | PM checks every row | drafts only: sets gates.plan from the tasks check and "skipped" for skipped phases; never sets review, qa, deliver or merge; grill not enforced |
| Dispatch protocol | Task subagents (fresh context) | fresh subagents for developer, reviewer, qa; architect and designer may run inline | one agent per role, in order; context = the producers of its reads |
| Evidence rule | yes | yes | build, qa and deliver are NOT RUN |
| Fix loop | yes | yes | not run: a blocking verdict ends the run at phase build (exit 3) |
| Human checkpoints | yes | yes | none; finish the run in Claude Code or Hermes |
| Retro | PM | PM | not written |

## Appendix: inspirations (non-normative)

Nothing here is a rule; each idea applies only as far as the section named says.

- Plan, grill, goal (Muse Code): the grill inside the plan gate on the full tier (SOP § Gates).
- Human approval gates and a circuit breaker (Relevance AI, Keystroke, Munder Difflin):
  SOP § Human checkpoints and SOP § Fix loop.
- Shared project memory (OpenHuman, Keystroke): memory.md, written by the PM from HANDOFF learnings
  and the Retro line.
- Append-only event log and resume (Muse Code, OpenHuman): log.md and SOP § Run lifecycle.
- Ticket keys for a per-ticket trace (Munder Difflin, Keystroke): DT-### keys in tasks.yaml, log.md
  and approvals.md.
- Retros (Keystroke, Relevance AI): SOP § Retro.
