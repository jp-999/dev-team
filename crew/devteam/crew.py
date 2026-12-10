"""Build a CrewAI crew from the canonical roles (drafts only).

The role markdown bodies become CrewAI agent backstories; each role's `reads:` become its task
context (the earlier roles that produce those files, `roles.context_names`). Agents get no tools,
so every task carries the NOT RUN rule. Tasks save no files: main.py writes each finished output
into the blackboard itself. CrewAI is imported lazily so `--plan` works without it.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

from .roles import REPO_ROOT, Role, context_names

# Keep CrewAI's storage (memory, embeddings cache) inside the repo instead of the
# user's home dir, so runs are self-contained and reproducible.
os.environ.setdefault("CREWAI_STORAGE_DIR", str(REPO_ROOT / "crew" / ".crewai_storage"))

DEFAULT_MODEL = "gpt-4o-mini"
# DEVTEAM_MODEL=tiers maps the role's frontmatter model to a Claude 5.5 model.
TIERS = {"opus": "anthropic/claude-opus-5-5"}
TIERS_OTHER = "anthropic/claude-sonnet-5-5"
MEMORY_TAIL = 4000

NOT_RUN_RULE = (
    "You cannot read or write files or run commands here. Put any code in fenced blocks headed by "
    "its file path. Report every build, test and smoke check as NOT RUN; never write PASS for a "
    "check you did not run. Do not add a HANDOFF block or edit state.json, tasks.yaml or log.md; "
    "the engine records them."
)
# Phrased so that an echoed instruction never parses as a verdict line.
_QA_END = ('End with a final line "Verdict: " followed by NOT RUN, or by FAIL if the drafts '
           "visibly miss an acceptance criterion.")
ENDINGS = {
    "orchestrator-pm": "End the spec with one fenced yaml block holding tasks: in the tasks.yaml schema "
                       "(id, key, title, owner, depends_on, status; developer tasks also acs and round).",
    "reviewer": 'End with a final line "Verdict: " followed by exactly one of APPROVED or CHANGES_REQUESTED.',
    "qa": _QA_END,
    "integrator": _QA_END,
}


def resolve_model(role: Role, model: Optional[str] = None) -> str:
    """--model, else $DEVTEAM_MODEL, else gpt-4o-mini; "tiers" picks by the role's frontmatter model."""
    name = model or os.getenv("DEVTEAM_MODEL") or DEFAULT_MODEL
    return TIERS.get(role.model, TIERS_OTHER) if name == "tiers" else name


def _memory_tail(blackboard: Path) -> str:
    path = blackboard / "memory.md"
    text = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
    return text[-MEMORY_TAIL:] or "none"


def ticket_seq(blackboard: Path) -> int:
    """state.json ticket_seq, the last issued DT number (SOP § Run lifecycle); 100 when unset."""
    try:
        seq = json.loads((blackboard / "state.json").read_text(encoding="utf-8")).get("ticket_seq")
    except (OSError, ValueError, AttributeError):
        return 100
    return seq if isinstance(seq, int) else 100


def _task_description(role: Role, requirement: str, blackboard: Path, memory: str,
                      tier: str, crew: List[str]) -> str:
    parts = [
        'Requirement from the human:\n"""\n{}\n"""'.format(requirement),
        "You are the {}. {}".format(role.profile, role.goal),
        "Inputs: {} (what earlier roles produced is given to you as context). Follow your role "
        "instructions as far as you can without tools and stay within the spec's scope. Produce "
        "only the content of {}/{} (no preamble); the engine saves it.".format(
            ", ".join(role.reads) or "the requirement", blackboard.name, role.artifact),
        "Project memory ({}/memory.md, last {} characters):\n{}".format(blackboard.name, MEMORY_TAIL, memory),
    ]
    if role.name == "orchestrator-pm":  # the engine picked the tier; spec.md and tasks.yaml must agree with it
        parts.append('The tier is {0} (set by --tier): write the Tier line as "Tier: {0} because set by --tier" '
                     "and plan tasks only for: {1}. Number task keys from DT-{2}.".format(
                         tier, ", ".join(crew), ticket_seq(blackboard) + 1))
    parts.append(NOT_RUN_RULE)
    if role.name in ENDINGS:
        parts.append(ENDINGS[role.name])
    return "\n\n".join(parts)


def _expected_output(role: Role) -> str:
    return "The complete content of {} for this change, with no preamble.".format(role.artifact)


def build_crew(requirement: str, roles: List[Role], blackboard: Path, model: Optional[str] = None,
               tier: str = "full"):
    """Return a configured CrewAI Crew. Requires crewai to be installed."""
    from crewai import LLM, Agent, Crew, Process, Task  # lazy import

    # OpenAI is built in; Anthropic comes from the crewai[anthropic] extra; Gemini, Bedrock and Azure
    # need their own extras, most others crewai[litellm]. A missing provider or key raises here and
    # main.py reports the run as failed.
    llms: Dict[str, object] = {}
    agents: Dict[str, "Agent"] = {}
    for r in roles:
        name = resolve_model(r, model)
        if name not in llms:
            llms[name] = LLM(model=name)
        agents[r.name] = Agent(
            role=r.profile,
            goal=r.goal,
            backstory=r.backstory,
            llm=llms[name],
            allow_delegation=False,
            verbose=True,
        )

    memory = _memory_tail(blackboard)
    context = context_names(roles)
    names = [r.name for r in roles]
    tasks: Dict[str, "Task"] = {}
    for r in roles:
        tasks[r.name] = Task(
            description=_task_description(r, requirement, blackboard, memory, tier, names),
            expected_output=_expected_output(r),
            agent=agents[r.name],
            context=[tasks[n] for n in context[r.name]],
        )

    return Crew(
        agents=list(agents.values()),
        tasks=list(tasks.values()),
        process=Process.sequential,
        verbose=True,
    )
