# Approvals (human checkpoints)

> Only orchestrator-pm files entries; roles ask through their HANDOFF block (status needs_approval). The run waits on a pending entry; independent tasks may continue. In chat harnesses the PM asks in chat and records the answer here.

**Always require approval (never auto-approved, whatever state.json autonomy says):** spend; scope changes; destructive or production operations (data, schema, prod); external side effects (emails, deploys, payments, publishing); new or upgraded dependencies; migrations; push, merge or opening a PR.

Entry: `- [ ] <ID> · <DT-###> · <action: exact command or diff summary> · requested by <role> · risk <low|med|high> · status pending · decided by - · when - · note <text or ->`
IDs: SPEC-n (spec sign-off), APPROVE-n (an Always item), ESCALATE-n (fix-loop cap, breaker stop or a task blocked twice), MERGE-n (merge gate).
Example: `- [ ] APPROVE-1 · DT-104 · npm install zod@3 · requested by developer · risk med · status pending · decided by - · when - · note -`; when decided, tick it, set status approved or rejected, decided by and when, and move it to Resolved.

## Pending

## Resolved
