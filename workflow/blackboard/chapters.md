# Chapters (craft groups)

> A run is one squad (the PM plus six delivery roles); the human is the only approver (approvals.md). Chapters group roles by craft; squads, chapter leads and the leadership council are office-view metaphors. Only orchestrator-pm edits this file, and only when the human asks.

| Chapter | Roles | Owns |
|---------|-------|------|
| Product | orchestrator-pm | Prioritization, scope, delivery flow |
| Design | designer | UX patterns, design system, a11y bar |
| Architecture | architect | Contracts, data standards, decisions |
| Engineering | developer | Code standards, libraries, unit tests |
| Quality | reviewer, qa | Review bar, acceptance tests, Definition of Done |
| Platform | integrator | Build, release, environments |
| Enablement | researcher, trainer, hr, compliance | Upskilling cycle (`scripts/upskill.py`); hr only when asked |

Delivery flow: PM -> (architect and designer in parallel) -> developer -> reviewer -> qa -> integrator -> PM (merge gate, then the human).
Escalations and approvals: the human, via approvals.md.

## Standards
### Product
-
### Design
-
### Architecture
-
### Engineering
-
### Quality
- Every AC has a passing automated acceptance test at the merge SHA (unless the tier skips qa).
- Every commit up to the merge SHA is covered by an APPROVED review.
- Verify passes from a clean checkout at the merge SHA (unless the tier skips deliver).
- No approvals.md entry is pending except the MERGE entry.
- Deferred ACs are listed with their DT keys in delivery.md, or in the MERGE entry when deliver is skipped.
### Platform
-
