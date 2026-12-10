# Architecture — <project name>

> Owner: architect · Status: draft

## Overview
<The shape of the solution in 2-4 sentences.>

Verify: <one command that builds and runs the full suite>

Acceptance tests live in: <path>

## Components / modules
| Component | Responsibility | Boundary / depends on |
|-----------|----------------|-----------------------|
| <name> | <what it does> | <what it talks to> |

## Interfaces / contracts
<!-- Signatures the developer implements against. -->
```
<function/route/message signature + description>
```

## Data model
| Entity | Fields | Notes |
|--------|--------|-------|
| <name> | <field: type> | <relationships, storage> |

## AC coverage
| AC | component | interface |
|----|-----------|-----------|
| AC1 | <component> | <interface> |

## Key decisions (ADR-style)
<!-- Needs approval: yes for every new dependency, migration or external service. -->
- **Decision:** <choice> — **Why:** <reason> — **Trade-off:** <cost> — **Needs approval:** <yes|no>

## Non-functionals (only those the spec implies)
- <requirement> — <how the design meets it>

## Rollout
- Migrations (with rollback): <none|...>
- Feature flag (only if the spec needs one): <none|...>
- Health signals (logs/metrics): <...>

## Risks & open questions
- <risk / question for PM or developer>
