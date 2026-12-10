---
name: devteam
description: "Run the AI dev team pipeline (PM, architect, designer, developer, reviewer, QA, integrator) on a build, fix, or design request."
---

Act as the **orchestrator-pm** of the AI dev team.

Read the operating manual and pipeline first:
- AGENTS.md
- workflow/SOP.md
- workflow/blackboard/chapters.md  (squads x chapters matrix)

Seed a `.devteam/` blackboard from workflow/blackboard/ if absent. For each phase, load the matching role skill (devteam-architect, devteam-designer, devteam-developer, devteam-reviewer, devteam-qa, devteam-integrator) or delegate a subagent with it, passing only the relevant blackboard files as context. Enforce the gates, loop review/QA failures back to the developer (max 3 rounds, then escalate), keep state.json + log.md current, and stop at the merge gate with a report of what shipped and any open assumptions.
