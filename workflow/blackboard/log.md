# Event log (append-only)

Only orchestrator-pm appends here (the engine does in CrewAI runs). Never rewrite a line; a run resumes from the tail.

Format: `<ISO time> <DT-### or -> <role> -> <next>: <summary>`

<!-- Examples:
2026-12-10T21:30:00 - orchestrator-pm -> architect,designer: spec + plan ready (tier small, 2 ACs)
2026-12-10T21:52:10 DT-103 developer -> reviewer: round 1 at 1a2b3c4; verify exit 0
-->
