#!/usr/bin/env python3
"""Offline self-check for the CrewAI engine: plain asserts, no LLM, no network, no pytest.

    python3 crew/tests/selfcheck.py              # stdlib checks; the crewai checks are skipped
    crew/.venv/bin/python crew/tests/selfcheck.py   # every check
"""
from __future__ import annotations

import atexit
import contextlib
import io
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import types
from pathlib import Path

CREW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CREW))
TMP = Path(tempfile.mkdtemp(prefix="devteam-selfcheck-")).resolve()
atexit.register(shutil.rmtree, str(TMP), True)
os.environ.update(
    HOME=str(TMP / "home"),  # crewai writes ~/.config and ~/Library at import
    CREWAI_STORAGE_DIR=str(TMP / "storage"),
    CREWAI_DISABLE_TELEMETRY="true",
    OTEL_SDK_DISABLED="true",
    DEVTEAM_MODEL="gpt-4o-mini",  # set before main() loads crew/.env, which never overrides it
    OPENAI_API_KEY="sk-selfcheck-offline",  # lets LLM("gpt-4o-mini") construct; nothing is sent
)


def _no_network(*args, **kwargs):
    raise OSError("selfcheck: network disabled")


socket.socket.connect = _no_network
socket.create_connection = _no_network

from devteam import crew as engine  # noqa: E402
from devteam import main as M  # noqa: E402
from devteam.roles import BLACKBOARD_TEMPLATES, SHARED, context_names, load_roles, parse_role_file  # noqa: E402

DELIVERY = ["orchestrator-pm", "architect", "designer", "developer", "reviewer", "qa", "integrator"]
PM, ARCH, DES, DEV, REV = DELIVERY[:5]
EXPECTED = {  # SOP lists; qa and integrator read architecture.md
    "full": {PM: [], ARCH: [PM], DES: [PM], DEV: [PM, ARCH, DES], REV: [PM, ARCH, DEV],
             "qa": [PM, ARCH, DES, DEV, REV], "integrator": [PM, ARCH, DEV, "qa"]},
    "small": {PM: [], ARCH: [PM], DEV: [PM, ARCH], REV: [PM, ARCH, DEV],
              "qa": [PM, ARCH, DEV, REV], "integrator": [PM, ARCH, DEV, "qa"]},
    "trivial": {PM: [], DEV: [PM], REV: [PM, DEV]},
}
VERDICTS = {
    "x\nVerdict: PASS": "PASS",
    "**VERDICT:** APPROVED": "APPROVED",
    "## Verdict: CHANGES REQUESTED": "CHANGES_REQUESTED",
    "Verdict: CHANGES_REQUESTED": "CHANGES_REQUESTED",
    "| AC1 | PASS |\nVerdict: FAIL": "FAIL",
    "Verdict: FAIL (NOT RUN)": "FAIL",
    "Verdict: NOT RUN": "NOT_RUN",
    "Verdict: PENDING\n<!-- allowed: APPROVED, CHANGES_REQUESTED -->": None,
    "no verdict line": None,
    "The verdict is APPROVED": None,
    "## Round 1\nVerdict: CHANGES_REQUESTED\n## Round 2\nVerdict: APPROVED": "APPROVED",
    "Verdict — PASS": "PASS",
}
LOG_LINE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d - [a-z-]+ -> [a-z-]+: .{1,200}")
PLAN_YAML = "tasks:\n  - id: T1\n    key: DT-101\n    title: AC1\n    owner: developer\n    acs: [AC1]\n    round: 0\n    depends_on: []\n    status: todo\n"
try:
    import yaml  # noqa: F401  (PyYAML ships with crewai)
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False


def delivery(tier="full"):
    return [r for r in load_roles() if r.track != "enablement" and r.name not in M.SKIP[tier]]


def run(fn, *args, **kwargs):
    """Call fn and return (result, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        result = fn(*args, **kwargs)
    return result, out.getvalue(), err.getvalue()


def state(bb):
    return json.loads((bb / "state.json").read_text(encoding="utf-8"))


def log_tail(bb, n):
    return (bb / "log.md").read_text(encoding="utf-8").splitlines()[-n:]


def fresh_run(name, requirement="Add a GET /users/{id} endpoint", tier="full"):
    bb = TMP / name / ".devteam"
    assert run(M.start_run, bb, requirement, tier)[0] == 0
    return bb


def outputs(**changes):
    """Fake task outputs for the full crew (what kickoff would have produced)."""
    out = {
        PM: "# Spec\n\n- [ ] AC1: Given a user, when GET /users/{id}, then 200\n",
        ARCH: "# Architecture\nVerify: make test\n",
        DES: "# Design\nNo UI: API only\n",
        DEV: "# Implementation\n```python\n# app.py\n```\nVerify: NOT RUN: no tools\n",
        REV: "# Review\n## DT-101 · Round 1\nVerdict: APPROVED\n",
        "qa": "# QA report\n## Round 1\n| AC1 | t | NOT RUN | no tools |\nVerdict: NOT RUN\n",
        "integrator": "# Delivery\n## Round 1\nVerdict: NOT RUN\n",
    }
    out.update(changes)
    return {k: v for k, v in out.items() if v is not None}


# ---- stdlib checks -----------------------------------------------------------------------

def check_repo_roles():
    """every agents/*.md parses; the pipeline is the 7 delivery roles, in order"""
    assert [r.name for r in delivery()] == DELIVERY, [r.name for r in delivery()]


def check_artifacts():
    """delivery artifacts are unique, never a shared file, and each has a template"""
    arts = [r.artifact for r in delivery()]
    assert len(set(arts)) == len(arts) and not set(arts) & SHARED, arts
    for a in arts:
        assert (BLACKBOARD_TEMPLATES / a).is_file(), a


def check_reads():
    """every read is produced by a delivery role, shared, or seeded from a template"""
    produced = {f for r in delivery() for f in r.writes}
    for r in load_roles():
        for f in r.reads:
            assert f in produced or f in SHARED or (BLACKBOARD_TEMPLATES / f).is_file(), (r.name, f)


def check_contexts():
    """task context comes from frontmatter reads/writes, per tier"""
    for tier, want in EXPECTED.items():
        got = context_names(delivery(tier))
        assert got == want, (tier, got)


def check_verdicts():
    """verdict(): the 13 cases; seeded templates and echoed instructions parse as no verdict"""
    for text, want in VERDICTS.items():
        assert M.verdict(text) == want, (text, M.verdict(text), want)
    assert M.verdict("Verdict: APPROVED | CHANGES_REQUESTED") == "APPROVED"  # why templates seed PENDING
    for name in ("review.md", "qa-report.md", "delivery.md"):
        assert M.verdict((BLACKBOARD_TEMPLATES / name).read_text(encoding="utf-8")) is None, name
    for line in engine.ENDINGS.values():
        assert M.verdict(line) is None, line
    names = [r.name for r in delivery()]
    for r in delivery():  # an agent that restates its Gate line or task must not flip its verdict
        for ln in r.backstory.splitlines():
            assert M.verdict(ln) is None, (r.name, ln)
        assert M.verdict(engine._task_description(r, "x", TMP / "none", "none", "full", names)) is None, r.name


def check_pm_task():
    """the PM's task names the --tier, the crew's roles and the next DT key from state.json"""
    bb = TMP / "pm-task" / ".devteam"
    bb.mkdir(parents=True)
    roles = delivery("trivial")
    names = [r.name for r in roles]
    text = engine._task_description(roles[0], "x", bb, "none", "trivial", names)
    assert ('The tier is trivial (set by --tier): write the Tier line as "Tier: trivial because set by --tier" '
            "and plan tasks only for: orchestrator-pm, developer, reviewer. Number task keys from DT-101.") in text, text
    (bb / "state.json").write_text(json.dumps({"ticket_seq": 107}), encoding="utf-8")
    assert "Number task keys from DT-108." in engine._task_description(roles[0], "x", bb, "none", "trivial", names)
    for r in roles[1:]:
        assert "The tier is" not in engine._task_description(r, "x", bb, "none", "trivial", names), r.name


GOOD = """---
name: x
profile: "X"
description: "devteam pipeline role: does x."
goal: 'Do x.' # comment
model: sonnet
track: build
chapter: engineering
order: 4
tools: Read, Grep
reads: [spec.md, "memory.md"]
writes: [implementation.md]
handoff_to: [reviewer] # suggested next
---

Body line.
"""
BAD = [  # (line to replace, replacement, expected message; P = the file path)
    ('description: "devteam pipeline role: does x."', "description: >",
     "P:4: unsupported frontmatter; use one-line values or [a, b] lists"),
    ("tools: Read, Grep", "tools:\n  - Read", "P:10: empty value for 'tools'"),
    ('description: "devteam pipeline role: does x."', "description: |2-",
     "P:4: unsupported frontmatter; use one-line values or [a, b] lists"),
    ('profile: "X"', "profile: {a: b}", "P:3: unsupported frontmatter; use one-line values or [a, b] lists"),
    ('profile: "X"', 'profile: "X \\" Y"', "P:3: unsupported frontmatter; use one-line values or [a, b] lists"),
    ('profile: "X"', 'profile: "X', "P:3: unsupported frontmatter; use one-line values or [a, b] lists"),
    ("reads: [spec.md, \"memory.md\"]", "reads: [spec.md", "P:11: unsupported frontmatter; use one-line values or [a, b] lists"),
    ("reads: [spec.md, \"memory.md\"]", "reads: [spec md]", "P:11: unsupported frontmatter; use one-line values or [a, b] lists"),
    ("reads: [spec.md, \"memory.md\"]", "reads: spec.md", "P:11: unsupported frontmatter; use one-line values or [a, b] lists"),
    ("tools: Read, Grep", "tools: Read, Grep\nallowed: x", "P:11: unknown key 'allowed'"),
    ("tools: Read, Grep", "tools: Read, Grep\ntools: Bash", "P:11: duplicate key 'tools'"),
    ("goal: 'Do x.' # comment\n", "", "P: missing required key 'goal'"),
    ("goal: 'Do x.' # comment", "goal: ''", "P:5: empty value for 'goal'"),
    ("name: x", "name: y", "P:2: name must match [a-z0-9-]+ and equal the file name 'x'"),
    ("model: sonnet", "model: gpt-4o", "P:6: model must be one of: opus, sonnet, haiku, inherit"),
    ("order: 4", "order: four", "P:9: order must be an integer"),
    ("writes: [implementation.md]", "writes: []",
     "P:12: writes must list at least one file unless track is enablement"),
    ("---\nname: x", "name: x", "P:1: missing frontmatter; start the file with '---' and close it with '---'"),
]


def check_parser_errors():
    """the strict parser reads one-line values and exits with file:line on anything else"""
    path = TMP / "agents" / "x.md"
    path.parent.mkdir(parents=True)
    path.write_text(GOOD, encoding="utf-8")
    meta, body = parse_role_file(path)
    assert (meta["goal"], meta["reads"], meta["handoff_to"], meta["order"], meta["skills"], body) == (
        "Do x.", ["spec.md", "memory.md"], ["reviewer"], 4, [], "Body line."), (meta, body)
    for old, new, want in BAD:
        assert old in GOOD, old
        path.write_text(GOOD.replace(old, new, 1), encoding="utf-8")
        try:
            parse_role_file(path)
            raise AssertionError("accepted: " + new)
        except SystemExit as exc:
            assert str(exc).replace(str(path), "P") == want, (new, str(exc))


def check_plan_output():
    """--plan prints one '<order>. <name> -> <artifact> | context | model' line per role, per tier"""
    def plan(*args):
        code, out, _ = run(M.main, ["--plan", *args])
        assert code == 0
        rows = [re.fullmatch(r"\d+\. (\S+) -> (\S+) \| context: \[(.*)\] \| model: (\S+)", ln)
                for ln in out.splitlines() if ln[:1].isdigit()]
        assert all(rows), out
        return [(m.group(1), m.group(2), [n for n in m.group(3).split(", ") if n], m.group(4)) for m in rows]

    for tier, want in EXPECTED.items():
        rows = plan("--tier", tier)
        assert [r[0] for r in rows] == [n for n in DELIVERY if n in want], (tier, rows)
        assert all(ctx == want[name] and model == "gpt-4o-mini" for name, _, ctx, model in rows), rows
    models = {r.name: r.model for r in delivery()}
    for name, _, _, model in plan("--model", "tiers"):
        assert model == ("anthropic/claude-opus-5-5" if models[name] == "opus" else "anthropic/claude-sonnet-5-5"), (name, model)


@contextlib.contextmanager
def without_crewai():
    saved = sys.modules.get("crewai")
    sys.modules["crewai"] = None  # makes "import crewai" raise ImportError
    try:
        yield
    finally:
        if saved is None:
            del sys.modules["crewai"]
        else:
            sys.modules["crewai"] = saved


def check_no_crewai():
    """without crewai a run exits 2 and seeds nothing"""
    bb = TMP / "nocrew" / ".devteam"
    with without_crewai():
        code, _, err = run(M.main, ["Build X", "--blackboard", str(bb)])
    assert code == 2 and "pip install -e ." in err and not bb.parent.exists(), (code, err)


def check_lifecycle():
    """run lifecycle: seed, archive a finished run, refuse an unfinished one unless --new"""
    bb = fresh_run("life", "Req\none")
    s = state(bb)
    for name in M.RUN_FILES + ("log.md", "memory.md", "approvals.md"):
        assert (bb / name).is_file(), name
    assert re.fullmatch(r"\d{8}-\d{6}", s["run_id"]) and s["request"] == "Req one", s
    assert (s["status"], s["tier"], s["tier_reason"], s["phase"], s["current_owner"]) == (
        "active", "full", "set by --tier", "spec", "orchestrator-pm"), s
    assert not any(v for v in s["gates"].values()) and s["updated_at"], s
    template_spec = (bb / "spec.md").read_text(encoding="utf-8")

    # an unfinished run is refused, nothing moves
    (bb / "spec.md").write_text("old spec", encoding="utf-8")
    code, _, err = run(M.start_run, bb, "Req two", "full")
    assert code == 2 and "An unfinished run ({}, status active)".format(s["run_id"]) in err and "--new" in err, err
    assert (bb / "spec.md").read_text(encoding="utf-8") == "old spec" and not (bb / "runs").exists()

    # a finished run is archived; project and ticket_seq carry over; kept files stay
    s.update(run_id="20000101-000001", status="done", project="Demo", ticket_seq=107)
    (bb / "state.json").write_text(json.dumps(s), encoding="utf-8")
    (bb / "log.md").write_text("kept log\n", encoding="utf-8")
    assert run(M.start_run, bb, "Req two", "small")[0] == 0
    old = bb / "runs" / "20000101-000001"
    assert (old / "spec.md").read_text(encoding="utf-8") == "old spec" and (old / "state.json").is_file()
    assert (bb / "spec.md").read_text(encoding="utf-8") == template_spec
    assert (bb / "log.md").read_text(encoding="utf-8") == "kept log\n"
    s = state(bb)
    assert (s["project"], s["ticket_seq"], s["request"], s["gates"]["grill"]) == ("Demo", 107, "Req two", "skipped"), s

    # --new archives an unfinished run as is; an existing archive is never overwritten
    s.update(run_id="20000101-000002")
    (bb / "state.json").write_text(json.dumps(s), encoding="utf-8")
    skipped = [r.artifact for r in load_roles() if r.name in M.SKIP["trivial"]]
    marker = "Skipped by orchestrator-pm: tier trivial (set by --tier)\n"
    assert run(M.start_run, bb, "Req three", "trivial", True, skipped)[0] == 0
    assert (bb / "runs" / "20000101-000002" / "state.json").is_file()
    assert all((bb / name).read_text(encoding="utf-8") == marker for name in skipped), skipped
    s = state(bb)
    assert [g for g, v in s["gates"].items() if v == "skipped"] == ["grill", "design", "qa", "deliver"], s
    s.update(run_id="20000101-000001", status="aborted")
    (bb / "state.json").write_text(json.dumps(s), encoding="utf-8")
    code, _, err = run(M.start_run, bb, "Req four", "full")
    assert code == 1 and "already exists" in err, err

    # a role the tier skips leaves a marker, but a file a human already wrote is kept
    other = TMP / "skip" / ".devteam"
    other.mkdir(parents=True)
    (other / "architecture.md").write_text("human notes", encoding="utf-8")
    assert run(M.start_run, other, "Typo fix", "trivial", False, skipped)[0] == 0
    assert (other / "architecture.md").read_text(encoding="utf-8") == "human notes"
    assert (other / "design.md").read_text(encoding="utf-8") == marker

    # a legacy state (no status, no run_id) and an unreadable one go to runs/legacy-*
    (bb / "state.json").write_text(json.dumps({"project": "Demo", "phase": "merge", "updated_at": "x"}), encoding="utf-8")
    assert run(M.start_run, bb, "Req five", "full")[0] == 0
    first = next((bb / "runs").glob("legacy-*"))
    first.rename(first.parent / "legacy-first")  # two legacy archives in one second share a name
    (bb / "state.json").write_text("{broken", encoding="utf-8")
    assert run(M.start_run, bb, "Req six", "full")[0] == 2
    assert run(M.start_run, bb, "Req six", "full", True)[0] == 0
    assert len(list((bb / "runs").glob("legacy-*"))) == 2 and state(bb)["request"] == "Req six"


def check_record_drafts():
    """drafts only: artifacts written into the blackboard (not the cwd), phase build, owner developer, exit 0"""
    bb = fresh_run("drafts")
    project = state(bb)["project"]
    pm = outputs()[PM] + ("\n```yaml\n" + PLAN_YAML + "```\n" if HAVE_YAML else "")
    cwd = TMP / "cwd"
    cwd.mkdir()
    here = os.getcwd()
    os.chdir(str(cwd))
    try:
        code, out, _ = run(M.record_run, bb, delivery(), outputs(**{PM: pm}))
    finally:
        os.chdir(here)
    assert code == 0 and "Drafts only: build, QA and deliver NOT RUN" in out, out
    assert not list(cwd.iterdir()), list(cwd.iterdir())
    for r in delivery()[1:]:
        assert (bb / r.artifact).read_text(encoding="utf-8") == outputs()[r.name], r.name
    s = state(bb)
    assert (s["phase"], s["current_owner"], s["status"], s["revisions"], s["project"]) == (
        "build", "developer", "active", 0, project), s
    assert not any(s["gates"][g] for g in ("review", "qa", "deliver", "merge")), s
    assert s["gates"]["plan"] is HAVE_YAML, s
    assert s["ticket_seq"] == (101 if HAVE_YAML else 100), s  # tasks.yaml issued DT-101
    lines = log_tail(bb, 8 if HAVE_YAML else 9)
    assert all(LOG_LINE.fullmatch(ln) for ln in lines), lines
    assert lines[0].endswith(" - orchestrator-pm -> architect: # Spec"), lines
    assert lines[-2].endswith(" - integrator -> developer: # Delivery"), lines
    assert lines[-1].endswith("orchestrator-pm -> developer: drafts only (review APPROVED, qa NOT_RUN, deliver NOT_RUN)"), lines
    if HAVE_YAML:
        assert (bb / "tasks.yaml").read_text(encoding="utf-8") == PLAN_YAML
        assert "```" not in (bb / "spec.md").read_text(encoding="utf-8")
    else:
        assert "tasks.yaml kept as the template" in lines[1], lines


def check_record_blocking():
    """review CHANGES_REQUESTED or qa FAIL -> phase build, owner developer, findings printed, exit 3"""
    rev = "# Review\n| R1-1 | major | app.py:3 | no 404 | add it | crash | open |\nVerdict: CHANGES_REQUESTED\n"
    bb = fresh_run("blocking")
    code, out, _ = run(M.record_run, bb, delivery(), outputs(**{REV: rev}))
    s = state(bb)
    assert code == 3 and "review.md: Verdict CHANGES_REQUESTED" in out and "R1-1 | major" in out, out
    assert (s["phase"], s["current_owner"], s["gates"]["review"]) == ("build", "developer", False), s
    assert log_tail(bb, 1)[0].endswith("orchestrator-pm -> developer: blocking verdict: review CHANGES_REQUESTED")
    bb = fresh_run("qa-fail")
    code, out, _ = run(M.record_run, bb, delivery(), outputs(qa="| Q1-1 | AC1 | x | y | z |\nVerdict: FAIL\n"))
    assert code == 3 and "Q1-1" in out and "Drafts only" not in out, out


def check_record_pass():
    """a QA or deliver PASS from tool-less agents is treated as NOT RUN and logged"""
    bb = fresh_run("pass")
    code, _, _ = run(M.record_run, bb, delivery(), outputs(qa="Verdict: PASS\n", integrator="Verdict: PASS\n"))
    lines = log_tail(bb, 3)
    assert code == 0 and state(bb)["gates"]["qa"] is False, lines
    assert lines[0].endswith("qa claimed PASS without tools; treated as NOT RUN"), lines
    assert lines[1].endswith("integrator claimed PASS without tools; treated as NOT RUN"), lines
    assert "drafts only (review APPROVED, qa NOT_RUN, deliver NOT_RUN)" in lines[2], lines


def check_record_unfinished():
    """a task that never finished -> exit 1 naming its artifact"""
    bb = fresh_run("unfinished")
    code, _, err = run(M.record_run, bb, delivery(), outputs(integrator=None))
    assert code == 1 and "Not written: delivery.md" in err and state(bb)["phase"] == "spec", err


def check_record_failed():
    """a failed kickoff keeps the finished outputs, sets status failed, logs it, exit 1"""
    bb = fresh_run("failed")
    done = {PM: outputs()[PM], ARCH: outputs()[ARCH]}
    code, _, err = run(M.record_run, bb, delivery(), done, RuntimeError("rate limited\nretry later"))
    assert code == 1 and "Run failed: rate limited" in err, err
    assert (bb / "architecture.md").read_text(encoding="utf-8") == done[ARCH]
    assert state(bb)["status"] == "failed"
    assert log_tail(bb, 1)[0].endswith(" - orchestrator-pm -> human: run failed: rate limited"), log_tail(bb, 1)


def check_plan_split():
    """the PM's yaml block becomes tasks.yaml; a malformed one keeps the template (gates.plan false)"""
    spec, plan = M.split_plan("# Spec\n```yaml\n" + PLAN_YAML + "```\n")
    assert (spec, plan) == ("# Spec\n", PLAN_YAML), (spec, plan)
    for block in ("tasks: [oops\n", "tasks: []\n", "tasks:\n  - id: T1\n    owner: developer\n"):
        text = "# Spec\n```yaml\n" + block + "```\n"
        assert M.split_plan(text) == (text, None), block
    bb = fresh_run("bad-plan")
    template = (bb / "tasks.yaml").read_text(encoding="utf-8")
    pm = "# Spec\n```yaml\ntasks: [oops\n```\n"
    assert run(M.record_run, bb, delivery(), outputs(**{PM: pm}))[0] == 0
    assert (bb / "tasks.yaml").read_text(encoding="utf-8") == template and state(bb)["gates"]["plan"] is False
    assert (bb / "spec.md").read_text(encoding="utf-8") == pm
    assert any("tasks.yaml kept as the template" in ln for ln in log_tail(bb, 10))
    assert state(bb)["ticket_seq"] == 100  # no plan, no keys issued

    # a uniformly indented block is written as valid YAML; ticket_seq becomes the highest key issued
    import yaml

    bb = fresh_run("indented-plan")
    pm = ("# Spec\n- AC1\n```yaml\n  project: demo\n  tasks:\n    - id: T1\n      key: DT-105\n"
          "      owner: developer\n      depends_on: []\n```\n")
    assert run(M.record_run, bb, delivery(), outputs(**{PM: pm}))[0] == 0
    plan = yaml.safe_load((bb / "tasks.yaml").read_text(encoding="utf-8"))
    assert plan["tasks"][0]["owner"] == "developer" and state(bb)["gates"]["plan"] is True, plan
    assert state(bb)["ticket_seq"] == 105, state(bb)
    s = state(bb)  # keys below the carried ticket_seq never move it back
    s["ticket_seq"] = 120
    (bb / "state.json").write_text(json.dumps(s), encoding="utf-8")
    assert run(M.record_run, bb, delivery(), outputs(**{PM: pm}))[0] == 0
    assert state(bb)["ticket_seq"] == 120, state(bb)


# ---- crewai checks (crew venv) ------------------------------------------------------------

def check_crew_build():
    """crew build: no output_file, context from frontmatter, NOT RUN rule, memory tail, '{id}' with no inputs"""
    from crewai.crews.utils import prepare_kickoff

    bb = TMP / "build" / ".devteam"
    bb.mkdir(parents=True)
    (bb / "memory.md").write_text("OLDEST-LINE\n" + "x" * 5000 + "\nMEMORY-TAIL {id}\n", encoding="utf-8")
    roles = delivery()
    crew = engine.build_crew("Add a GET /users/{id} endpoint", roles, bb)
    names = {id(t): r.name for r, t in zip(roles, crew.tasks)}
    for r, t in zip(roles, crew.tasks):
        assert t.output_file is None, r.name
        assert [names[id(c)] for c in t.context] == EXPECTED["full"][r.name], r.name
        assert engine.NOT_RUN_RULE in t.description and "MEMORY-TAIL {id}" in t.description, r.name
        assert "OLDEST-LINE" not in t.description, r.name
        assert engine.ENDINGS.get(r.name, "") in t.description and r.artifact in t.expected_output, r.name
        assert t.agent.tools == [], r.name
        assert ("plan tasks only for: " + ", ".join(DELIVERY) + ".") in t.description or r.name != PM, r.name
    assert run(prepare_kickoff, crew, None)[0] is None  # inputs=None: crewai skips "{...}" interpolation


def check_tiers_model():
    """DEVTEAM_MODEL=tiers puts opus roles on claude-opus-5-5; a missing anthropic extra is not swallowed"""
    try:
        crew = engine.build_crew("x", delivery(), TMP / "tiers", model="tiers")
    except ImportError as exc:
        assert "anthropic" in str(exc).lower(), exc  # crewai[anthropic] not installed in this venv
        return
    for r, a in zip(delivery(), crew.agents):
        assert ("claude-opus-5-5" if r.model == "opus" else "claude-sonnet-5-5") in str(a.llm.model), (r.name, a.llm.model)


def check_main_wiring():
    """main(): outputs are recorded after kickoff, also when it fails part-way (status failed, exit 1)"""
    tiers = []

    def fake_build(requirement, roles, blackboard, model=None, tier="full", fail=False):
        tiers.append(tier)
        texts = outputs()
        tasks = [types.SimpleNamespace(output=types.SimpleNamespace(raw=texts[r.name])) for r in roles]
        if fail:
            for t in tasks[2:]:
                t.output = None

        def kickoff():
            if fail:
                raise RuntimeError("401 invalid api key")
        return types.SimpleNamespace(tasks=tasks, kickoff=kickoff)

    real = engine.build_crew
    try:
        engine.build_crew = fake_build
        bb = TMP / "wired" / ".devteam"
        code, out, _ = run(M.main, ["Add a GET /users/{id} endpoint", "--blackboard", str(bb), "--tier", "small"])
        assert code == 0 and "Drafts only" in out and state(bb)["phase"] == "build", out
        assert tiers == ["small"] and state(bb)["tier"] == "small", tiers  # the crew gets the --tier too
        code, _, err = run(M.main, ["Another", "--blackboard", str(bb)])
        assert code == 2 and "An unfinished run" in err, err
        engine.build_crew = lambda *a, **k: fake_build(*a, fail=True, **k)
        code, _, err = run(M.main, ["Another", "--blackboard", str(bb), "--new"])
        assert code == 1 and "Run failed: 401 invalid api key" in err, err
        assert state(bb)["status"] == "failed" and (bb / "architecture.md").read_text(encoding="utf-8") == outputs()[ARCH]
        assert log_tail(bb, 1)[0].endswith("orchestrator-pm -> human: run failed: 401 invalid api key")
    finally:
        engine.build_crew = real


def main():
    checks = [check_repo_roles, check_artifacts, check_reads, check_contexts, check_verdicts, check_pm_task,
              check_parser_errors, check_plan_output, check_no_crewai, check_lifecycle,
              check_record_drafts, check_record_blocking, check_record_pass, check_record_unfinished,
              check_record_failed]
    skipped = []
    if HAVE_YAML:
        checks.append(check_plan_split)
    else:
        skipped.append("plan split (PyYAML not installed)")
    try:
        import crewai  # noqa: F401
        checks += [check_crew_build, check_tiers_model, check_main_wiring]
    except ImportError:
        skipped.append("crewai not installed (crew build, kickoff inputs, tiers, main wiring)")
    for check in checks:
        check()
        print("ok:", check.__doc__)
    for what in skipped:
        print("skipped:", what)
    print("selfcheck passed: {} checks".format(len(checks)))


if __name__ == "__main__":
    main()
