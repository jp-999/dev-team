"""CLI entry point for the CrewAI engine (drafts only).

CrewAI drafts the whole change (spec, design, code in fenced blocks, review, test plan, delivery
plan) but cannot read files or run commands, so build, QA and deliver come back NOT RUN; finish
the run in Claude Code or Hermes.

Examples:
    devteam --plan                              # show the pipeline, no LLM calls
    devteam "Build a URL shortener"             # draft the change with the full crew
    devteam --tier small "Fix the date parser"  # no designer (SOP § Tiers)

Exit codes: 0 drafts written · 1 run failed or an artifact is missing · 2 CrewAI not installed or
an unfinished run is on the blackboard · 3 a blocking verdict (review CHANGES_REQUESTED, QA or
deliver FAIL).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import shutil
import sys
import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .crew import resolve_model, ticket_seq
from .roles import BLACKBOARD_TEMPLATES, Role, context_names, load_roles

SKIP = {"trivial": {"architect", "designer", "qa", "integrator"}, "small": {"designer"}, "full": set()}
SKIPPED_GATES = {"trivial": ("grill", "design", "qa", "deliver"), "small": ("grill",), "full": ()}
RUN_FILES = ("spec.md", "tasks.yaml", "architecture.md", "design.md", "implementation.md",
             "review.md", "qa-report.md", "delivery.md", "state.json")
FINISHED = ("done", "aborted", "failed")
CHECKS = (("review", "reviewer"), ("qa", "qa"), ("deliver", "integrator"))

V = re.compile(r'^[\W_]*VERDICT[\W_]*(APPROVED|CHANGES[ _]REQUESTED|PASS|FAIL|NOT[ _]RUN)\b', re.I | re.M)
PLAN = re.compile(r"^```ya?ml[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
FINDING = re.compile(r"\b[RQD]\d+-\d+\b")


def verdict(text):
    """The last Verdict line: APPROVED | CHANGES_REQUESTED | PASS | FAIL | NOT_RUN | None (fails closed)."""
    hits = V.findall(text or "")
    return hits[-1].upper().replace(" ", "_") if hits else None


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _first_line(text: str) -> str:
    return next((ln.strip() for ln in text.splitlines() if ln.strip()), "(empty)")[:120]


def _log(blackboard: Path, entries: List[str]) -> None:
    """Append '<ISO time> - <role> -> <next>: <summary>' lines to log.md (SOP § Blackboard and ownership)."""
    path = blackboard / "log.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    with path.open("a", encoding="utf-8") as fh:
        fh.write(("" if not text or text.endswith("\n") else "\n")
                 + "".join("{} - {}\n".format(_now(), e) for e in entries))


def _state(blackboard: Path, gates: Optional[Dict[str, object]] = None, **changes) -> Dict[str, object]:
    path = blackboard / "state.json"
    state = json.loads(path.read_text(encoding="utf-8"))
    state.update(changes)
    state.setdefault("gates", {}).update(gates or {})
    state["updated_at"] = _now()
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return state


def seed_blackboard(blackboard: Path) -> None:
    """Copy the blackboard templates into the run directory if not already present."""
    blackboard.mkdir(parents=True, exist_ok=True)
    if BLACKBOARD_TEMPLATES.is_dir():
        for tpl in sorted(BLACKBOARD_TEMPLATES.glob("*")):
            dest = blackboard / tpl.name
            if not dest.exists():
                shutil.copy(tpl, dest)


def start_run(blackboard: Path, requirement: str, tier: str, new: bool = False, skipped: Sequence[str] = ()) -> int:
    """SOP § Run lifecycle: archive a finished run (an unfinished one only with --new), seed the
    templates and open the run in state.json. `skipped` = artifacts of the roles the tier skips.
    Returns 0, or the exit code if the run must not start."""
    path = blackboard / "state.json"
    old: Optional[Dict[str, object]] = {}
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            old = None
        if not isinstance(old, dict):
            old = None
    if old is None or old.get("run_id") or old.get("updated_at"):  # the blackboard holds a run
        status = old.get("status") if old else None
        if not new and (old is None or (status is not None and status not in FINISHED)):
            if old is None:
                print("{} is not a valid state file; fix it, or pass --new to archive the run files.".format(path),
                      file=sys.stderr)
            else:
                print("An unfinished run ({}, status {}) is on this blackboard; finish it in Claude Code or "
                      "Hermes, or pass --new to archive it.".format(old.get("run_id") or "-", status),
                      file=sys.stderr)
            return 2
        run_id = str((old or {}).get("run_id") or "")
        if not re.fullmatch(r"[\w-]+", run_id):  # also keeps a bad run_id from escaping runs/
            run_id = "legacy-" + _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = blackboard / "runs" / run_id
        if dest.exists():
            print("Cannot archive the previous run: {} already exists.".format(dest), file=sys.stderr)
            return 1
        dest.mkdir(parents=True)
        for name in RUN_FILES:
            if (blackboard / name).exists():
                shutil.move(str(blackboard / name), str(dest / name))
        print("Archived the previous run to {}".format(dest))
    carry = {k: old[k] for k in ("project", "ticket_seq") if old and k in old}
    blackboard.mkdir(parents=True, exist_ok=True)
    for name in skipped:  # SOP § Tiers; only files missing now, so nothing a human wrote is replaced
        if not (blackboard / name).exists():
            (blackboard / name).write_text("Skipped by orchestrator-pm: tier {} (set by --tier)\n".format(tier),
                                           encoding="utf-8")
    seed_blackboard(blackboard)
    _state(blackboard, gates={g: "skipped" for g in SKIPPED_GATES[tier]}, **carry,
           run_id=_dt.datetime.now().strftime("%Y%m%d-%H%M%S"), request=" ".join(requirement.split()),
           status="active", tier=tier, tier_reason="set by --tier", phase="spec",
           current_owner="orchestrator-pm")
    return 0


def split_plan(text: str) -> Tuple[str, Optional[str]]:
    """Split the PM's last fenced yaml block off its spec. Returns (spec, tasks_yaml) when the block
    holds a valid plan (a non-empty tasks list; every task has an owner and depends_on), else (text, None)."""
    blocks = list(PLAN.finditer(text))
    if not blocks:
        return text, None
    import yaml  # PyYAML ships with crewai

    m = blocks[-1]
    body = textwrap.dedent(m.group(1)).strip() + "\n"  # validate exactly what tasks.yaml will hold
    try:
        plan = yaml.safe_load(body)
    except yaml.YAMLError:
        return text, None
    tasks = plan.get("tasks") if isinstance(plan, dict) else None
    if not (isinstance(tasks, list) and tasks
            and all(isinstance(t, dict) and t.get("owner") and "depends_on" in t for t in tasks)):
        return text, None
    return (text[:m.start()] + text[m.end():]).strip() + "\n", body


def record_run(blackboard: Path, roles: List[Role], outputs: Dict[str, str],
               error: Optional[BaseException] = None) -> int:
    """Everything after kickoff: write each finished task's output to its artifact, log it, then
    derive state.json from the parsed verdicts. `outputs` maps role name -> raw output of the tasks
    that finished. Returns the exit code. Never sets the review, qa, deliver or merge gates."""
    entries: List[str] = []
    gates: Dict[str, object] = {}
    seq: Dict[str, object] = {}  # ticket_seq, once the plan issues DT keys
    for i, r in enumerate(roles):
        if r.name not in outputs:
            continue
        nxt = roles[i + 1].name if i + 1 < len(roles) else "developer"
        text, note = outputs[r.name], None
        if r.name == "orchestrator-pm":
            text, plan = split_plan(text)
            gates["plan"] = plan is not None
            if plan is None:
                note = "no valid tasks block in the spec; tasks.yaml kept as the template"
            else:
                (blackboard / "tasks.yaml").write_text(plan, encoding="utf-8")
                keys = [int(n) for n in re.findall(r"\bDT-(\d+)\b", plan)]
                if keys:  # SOP § Run lifecycle: ticket_seq is the last issued DT number
                    seq["ticket_seq"] = max(keys + [ticket_seq(blackboard)])
        (blackboard / r.artifact).write_text(text, encoding="utf-8")
        entries.append("{} -> {}: {}".format(r.name, nxt, _first_line(text)))
        if note:
            entries.append("orchestrator-pm -> {}: {}".format(nxt, note))

    if error is not None:
        reason = str(error) or type(error).__name__
        print("Run failed: {}".format(reason), file=sys.stderr)
        _log(blackboard, entries + ["orchestrator-pm -> human: run failed: {}".format(_first_line(reason))])
        _state(blackboard, gates=gates, status="failed", **seq)
        return 1
    missing = [r.artifact for r in roles if r.name not in outputs]
    if missing:
        print("Not written: {}".format(", ".join(missing)), file=sys.stderr)
        _log(blackboard, entries + ["orchestrator-pm -> human: not written: {}".format(", ".join(missing))])
        _state(blackboard, gates=gates, **seq)
        return 1

    found: Dict[str, Optional[str]] = {}
    for key, role in CHECKS:
        if role not in outputs:
            continue  # skipped by the tier
        found[key] = verdict(outputs[role])
        if key != "review" and found[key] == "PASS":  # the agents had no tools, so nothing was run
            entries.append("orchestrator-pm -> developer: {} claimed PASS without tools; treated as NOT RUN".format(role))
            found[key] = "NOT_RUN"
    blocking = [(k, v) for k, v in found.items() if v in ("CHANGES_REQUESTED", "FAIL")]
    if blocking:
        final = "blocking verdict: " + ", ".join("{} {}".format(k, v) for k, v in blocking)
    else:
        final = "drafts only ({})".format(", ".join("{} {}".format(k, v or "none") for k, v in found.items()))
    _log(blackboard, entries + ["orchestrator-pm -> developer: " + final])
    _state(blackboard, gates=gates, phase="build", current_owner="developer", **seq)

    written = [r.artifact for r in roles] + (["tasks.yaml"] if gates.get("plan") else [])
    print("Wrote {} to {}".format(", ".join(written), blackboard))
    artifact = {r.name: r.artifact for r in roles}
    for key, value in blocking:
        role = dict(CHECKS)[key]
        print("{}: Verdict {}".format(artifact[role], value))
        findings = [ln.strip() for ln in outputs[role].splitlines() if FINDING.search(ln)]
        for ln in findings or ["(no finding ids)"]:
            print("  " + ln)
    if not blocking:
        print("Drafts only: build, QA and deliver NOT RUN; finish the run in Claude Code or Hermes")
    return 3 if blocking else 0


def print_plan(roles: List[Role], tier: str, model: Optional[str] = None) -> None:
    context = context_names(roles)
    print("AI dev team pipeline (CrewAI, drafts only), tier {}, {} roles".format(tier, len(roles)))
    for r in roles:
        print("{}. {} -> {} | context: [{}] | model: {}".format(
            r.order, r.name, r.artifact, ", ".join(context[r.name]), resolve_model(r, model)))


def main(argv=None) -> int:
    try:
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    except ImportError:
        pass
    parser = argparse.ArgumentParser(
        prog="devteam", description="Draft a change with the AI dev team (CrewAI engine, drafts only)."
    )
    parser.add_argument("requirement", nargs="?", help="What to build.")
    parser.add_argument(
        "--blackboard", default=".devteam", help="Shared coordination dir (default: .devteam)."
    )
    parser.add_argument("--model", default=None,
                        help="LLM model, or 'tiers' (default: $DEVTEAM_MODEL or gpt-4o-mini).")
    parser.add_argument("--tier", choices=sorted(SKIP), default="full",
                        help="trivial, small or full (default); see the Tiers section of workflow/SOP.md.")
    parser.add_argument("--plan", action="store_true", help="Print the pipeline and exit (no LLM calls).")
    parser.add_argument("--new", action="store_true",
                        help="Archive an unfinished run on the blackboard and start a new one.")
    args = parser.parse_args(argv)

    delivery = [r for r in load_roles() if r.track != "enablement"]
    roles = [r for r in delivery if r.name not in SKIP[args.tier]]
    if not roles:
        print("No roles found in agents/. Is the repo intact?", file=sys.stderr)
        return 1
    assert len({r.artifact for r in roles}) == len(roles), "two roles write the same artifact"

    if args.plan or not args.requirement:
        print_plan(roles, args.tier, args.model)
        if not args.requirement:
            print('\nProvide a requirement to run, e.g.: devteam "Build a URL shortener"')
        return 0

    try:
        import crewai  # noqa: F401
    except ImportError:
        print(
            "CrewAI is not installed. Install it (with the crewai[anthropic] extra) with:\n"
            "  cd crew && ./.venv/bin/python -m pip install -e .",
            file=sys.stderr,
        )
        return 2

    blackboard = Path(args.blackboard).resolve()
    skipped = [r.artifact for r in delivery if r.name in SKIP[args.tier]]
    code = start_run(blackboard, args.requirement, args.tier, args.new, skipped)
    if code:
        return code
    print("Blackboard: {}".format(blackboard))

    from .crew import build_crew

    crew, error = None, None
    try:
        crew = build_crew(args.requirement, roles, blackboard, model=args.model, tier=args.tier)
        crew.kickoff()  # no inputs: the descriptions are final, and "{id}" in a request must stay text
    except Exception as exc:
        error = exc
    finally:  # keep the outputs already paid for, even when the run stops part-way
        outputs = {} if crew is None else {
            r.name: t.output.raw for r, t in zip(roles, crew.tasks) if t.output is not None
        }
        code = record_run(blackboard, roles, outputs, error)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
