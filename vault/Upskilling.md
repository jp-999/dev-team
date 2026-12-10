---
tags: [moc, upskilling]
---
# Upskilling

`scripts/upskill.py` runs the L&D cycle (`workflow/upskilling.md`) at 09:00 and 21:00 through
launchd, or when run by hand. It collects candidate practices from GitHub, Medium and Hacker News;
then the [[researcher]] picks at most one, the [[trainer]] drafts a one-line change to one delivery
role's `## Craft upgrades`, and [[compliance]] clears or rejects it. A cleared change that passes the
script's checks is committed locally and never pushed.

The script writes one note per cycle under `improvements/`, tagged `#upskilling` plus its status:
`candidate` (nothing adopted), `adopted` (the commit SHA is in `adopted_in`) or `rejected`
(Compliance or the script's guard said no). Browse them via the Obsidian graph, or the generated
[[Backlinks]] index.

#upskilling #enablement
