#!/usr/bin/env python3
"""Regenerate the harness copies of the canonical roles (agents/*.md) and skills (skills/*/SKILL.md).

Project outputs (each carries a "devteam:generated" marker line right after its frontmatter; only a
file whose marker names the source of that very path is ever deleted):
  .claude/agents/<name>.md                        Claude Code subagents
  .claude/skills/<skill>/SKILL.md                 Claude Code skills
  .hermes/skills/devteam/devteam-<name>/SKILL.md  Hermes Agent role skills, plus the shared skills
                                                  and a `devteam` skill that points at AGENTS.md

  python3 scripts/sync_harnesses.py          regenerate; delete generated files no longer produced
  python3 scripts/sync_harnesses.py --check  write nothing; exit 1 if a generated file is out of date
  python3 scripts/sync_harnesses.py --user   also install the 7 delivery roles as devteam-<role>,
                                             the skills and /devteam into ~/.claude (and Hermes)

Pure standard library; runs on Python 3.9+.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "crew"))
from devteam.roles import parse_role_file  # the one strict frontmatter parser (LG-26)

AGENTS_DIR = ROOT / "agents"
CLAUDE_DIR = ROOT / ".claude" / "agents"
SKILLS_DIR = ROOT / "skills"
CLAUDE_SKILLS_DIR = ROOT / ".claude" / "skills"
HERMES_SKILLS_DIR = ROOT / ".hermes" / "skills" / "devteam"  # Hermes layout: skills/<category>/<name>/SKILL.md
# The only places generated files live; .claude/commands, launch.json, worktrees and settings are never scanned.
PROJECT_GLOBS = [(CLAUDE_DIR, "*.md"), (CLAUDE_SKILLS_DIR, "*/SKILL.md"), (HERMES_SKILLS_DIR, "*/SKILL.md")]

CLAUDE_KEYS = ["name", "description", "tools", "model", "skills"]
MARK = "<!-- devteam:generated from "
# Lines only the pre-marker version of this script wrote, so --user may refresh those copies.
LEGACY = ("Act as the **orchestrator-pm** of the AI dev team.", "> Generated from `agents/")
HANDOFF = (
    "End every reply with this HANDOFF block (SOP § Dispatch protocol):\n"
    "\n"
    "```text\n"
    "HANDOFF\n"
    "status: done | blocked | needs_approval\n"
    "artifact: .devteam/<file> | none\n"
    "next: <suggested role>\n"
    "needs: none | <missing input> | DT-### <action> <risk>\n"
    "learnings: none | <up to 3 short items separated by ;>\n"
    "```"
)
PIPELINE_DESC = "Run the AI dev team pipeline on a build, fix, or design request."
REPO_PATH = re.compile(r"`(AGENTS\.md|(?:workflow|agents|scripts|skills)/[^`\s]*)`")
# User-scope pointers: only the clone's own files resolve against it; the blackboard is per project.
USER_PATHS = ("resolve its repo paths (AGENTS.md, agents/, workflow/, scripts/, skills/) against {r}; "
              "`.devteam/` stays at the root of the current project.")


def marker(src):
    return "{}{} by scripts/sync_harnesses.py; edit {}, not this file -->".format(MARK, src, src)


def _as_str(v):
    return ", ".join(v) if isinstance(v, list) else str(v)


def _role_text(meta, body):
    """Contract line, HANDOFF block (delivery roles except the PM) and body, one blank line apart."""
    def names(key):
        return ", ".join(meta[key]) or "none"

    blocks = ["> Reads: {} · Writes: {} · Suggested next: {}".format(
        names("reads"), names("writes"), names("handoff_to"))]
    if meta["track"] != "enablement" and meta["name"] != "orchestrator-pm":
        blocks.append(HANDOFF)
    return "\n\n".join(blocks + [body.rstrip()]) + "\n"


def to_claude(meta, body, name=None):
    out = ["---"]
    for k in CLAUDE_KEYS:
        v = name if k == "name" and name else meta.get(k)
        if not v:
            continue  # no skills -> no line
        out.append("{}: {}".format(k, json.dumps(v, ensure_ascii=False) if k == "description" else _as_str(v)))
    out += ["---", marker("agents/{}.md".format(meta["name"]))]
    return "\n".join(out) + "\n\n" + _role_text(meta, body)


def to_hermes(meta, body):
    """A role as a Hermes Agent skill named devteam-<role>; no tools or model (Claude-only settings)."""
    head = "---\nname: devteam-{n}\ndescription: {d}\n---\n{m}\n\n# Role: {p} (`{n}`)\n\n".format(
        n=meta["name"], d=json.dumps(meta["description"], ensure_ascii=False),
        m=marker("agents/{}.md".format(meta["name"])), p=meta["profile"])
    return head + _role_text(meta, body)


def pipeline_skill(user=False):
    """The Hermes `devteam` skill: a pointer to the one Orchestration directive in AGENTS.md."""
    if user:
        text = ("Read {r}/AGENTS.md and {r}/agents/orchestrator-pm.md, then follow the Orchestration directive "
                "in AGENTS.md; " + USER_PATHS).format(r=ROOT)
    else:
        text = ("Read AGENTS.md and agents/orchestrator-pm.md, then follow the Orchestration directive in "
                "AGENTS.md. Paths are relative to the dev-team repo root (the folder that contains AGENTS.md).")
    return "---\nname: devteam\ndescription: {}\n---\n{}\n\n{}\n".format(
        json.dumps(PIPELINE_DESC), marker("AGENTS.md"), text)


def user_command():
    """~/.claude/commands/devteam.md: the same pointer, with this clone's absolute paths."""
    return (
        "---\n"
        "description: Run the AI dev team pipeline on a request\n"
        "argument-hint: [what to build]\n"
        "---\n"
        "{m}\n"
        "Read {r}/AGENTS.md and {r}/agents/orchestrator-pm.md, then follow the Orchestration directive in "
        "AGENTS.md; " + USER_PATHS + " In this install the role subagents are named devteam-<role>.\n"
        "\n"
        "Requirement:\n"
        "$ARGUMENTS\n"
    ).format(m=marker("AGENTS.md"), r=ROOT)


def _after_frontmatter(lines):
    """Index of the first line after the frontmatter (0 when there is none): where the marker goes."""
    return lines.index("---", 1) + 1 if lines[0] == "---" and "---" in lines[1:] else 0


def with_marker(text, src):
    """A skill file with the marker as the first line after its frontmatter (first line without one)."""
    lines = text.split("\n")
    i = _after_frontmatter(lines)
    return "\n".join(lines[:i] + [marker(src)] + lines[i:])


def absolutize(body):
    """Point a role body's backticked repo paths at this clone, for copies installed outside it."""
    return REPO_PATH.sub(lambda m: "`{}/{}`".format(ROOT, m.group(1)), body)


def render_project(roles, skills):
    """{path: text} of every project output."""
    out = {}
    for meta, body in roles:
        out[CLAUDE_DIR / "{}.md".format(meta["name"])] = to_claude(meta, body)
        out[HERMES_SKILLS_DIR / "devteam-{}".format(meta["name"]) / "SKILL.md"] = to_hermes(meta, body)
    out[HERMES_SKILLS_DIR / "devteam" / "SKILL.md"] = pipeline_skill()
    for name, text in skills.items():
        out[CLAUDE_SKILLS_DIR / name / "SKILL.md"] = text
        out[HERMES_SKILLS_DIR / name / "SKILL.md"] = text
    return out


def _text(p):
    return p.read_text(encoding="utf-8", errors="replace")


def is_generated(p):
    """True only for a file this script writes at this path: the line after its frontmatter is the
    marker for the source this path is rendered from. A copy saved under another name, or a file that
    only quotes the marker, is the user's: never deleted or overwritten (D12)."""
    lines = _text(p).split("\n")
    i = _after_frontmatter(lines)
    own = p.parent.name if p.name == "SKILL.md" else p.stem
    # devteam-<role> names are rendered everywhere except the project's .claude/agents (<role>.md)
    role = own[len("devteam-"):] if own.startswith("devteam-") and p.parent != CLAUDE_DIR else own
    srcs = ["agents/%s.md" % role, "skills/%s/SKILL.md" % own] + (["AGENTS.md"] if own == "devteam" else [])
    return i < len(lines) and lines[i] in [marker(s) for s in srcs]


def scan(globs):
    return sorted(p for d, pattern in globs for p in d.glob(pattern) if p.is_file())


def write(rendered, may_overwrite=None):
    """Write every file whose content differs; return the paths written."""
    written = []
    for p, text in sorted(rendered.items()):
        data = text.encode("utf-8")
        if p.exists():
            if p.read_bytes() == data:
                continue
            if may_overwrite and not may_overwrite(p):
                print("skipped (exists, not generated by devteam): {}".format(p))
                continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        written.append(p)
    return written


def remove_stale(rendered, globs, show, report_unmanaged):
    """Delete generated files that this run did not produce; never a file without the marker."""
    for p in scan(globs):
        if p in rendered:
            continue
        if not is_generated(p):
            if report_unmanaged:
                print("not managed (kept): {}".format(show(p)))
            continue
        p.unlink()
        if p.name == "SKILL.md":
            try:
                p.parent.rmdir()
            except OSError:
                pass  # the skill dir holds other files
        print("removed stale: {}".format(show(p)))


def rel(p):
    return p.relative_to(ROOT).as_posix()


def check(rendered):
    """Compare the rendered outputs with disk; 1 on any drift. Writes nothing."""
    drift = 0
    for p, text in sorted(rendered.items()):
        if not p.is_file():
            print("missing: {}".format(rel(p)))
        elif p.read_bytes() != text.encode("utf-8"):
            print("changed: {}".format(rel(p)))
        else:
            continue
        drift += 1
    for p in scan(PROJECT_GLOBS):
        if p in rendered:
            continue
        if is_generated(p):
            print("orphan: {}".format(rel(p)))
            drift += 1
        else:
            print("not managed: {}".format(rel(p)))
    if drift:
        return 1
    print("up to date: {} files".format(len(rendered)))
    return 0


def install_user(roles, skills):
    """Install into ~/.claude (and Hermes, if present) after the project sync: the delivery roles as
    devteam-<role>, the skills and /devteam. Only a generated file (is_generated) is ever deleted; a
    file is overwritten only if it is generated, or the pre-marker version of this script wrote it
    (LEGACY lines, or a verbatim copy of a skill source)."""
    if (ROOT / ".git").is_file():
        print("warning: {} is a git worktree; the user-level files will point at it".format(ROOT))
    claude = Path.home() / ".claude"
    delivery = [(meta, absolutize(body)) for meta, body in roles if meta["track"] != "enablement"]
    out = {claude / "commands" / "devteam.md": user_command()}
    for meta, body in delivery:
        out[claude / "agents" / "devteam-{}.md".format(meta["name"])] = to_claude(meta, body, "devteam-" + meta["name"])
    for name, text in skills.items():
        out[claude / "skills" / name / "SKILL.md"] = text
    globs = [(claude / "agents", "devteam-*.md"), (claude / "skills", "*/SKILL.md")]

    hermes = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
    hermes_dir = hermes / "skills" / "devteam"
    if hermes.is_dir():
        for meta, body in delivery:
            out[hermes_dir / "devteam-{}".format(meta["name"]) / "SKILL.md"] = to_hermes(meta, body)
        out[hermes_dir / "devteam" / "SKILL.md"] = pipeline_skill(user=True)
        for name, text in skills.items():
            out[hermes_dir / name / "SKILL.md"] = text
        globs.append((hermes_dir, "*/SKILL.md"))
    else:
        print("Hermes not found at {}; skipped".format(hermes))

    # The pre-marker installer copied skills verbatim: an exact copy of the source is ours to refresh.
    plain = {d / n / "SKILL.md": (SKILLS_DIR / n / "SKILL.md").read_text(encoding="utf-8")
             for n in skills for d in (claude / "skills", hermes_dir)}
    written = write(out, lambda p: is_generated(p) or any(s in _text(p) for s in LEGACY) or _text(p) == plain.get(p))
    remove_stale(out, globs, str, report_unmanaged=False)
    print("Installed (user scope): {} of {} files written".format(len(written), len(out)))
    for p in written:
        print("  {}".format(p))

    old = [claude / "agents" / "{}.md".format(meta["name"]) for meta, _ in roles]
    old = [p for p in old if p.exists()]
    if old:
        print("Old unprefixed devteam agents found. Remove them with: rm {}".format(
            " ".join('"{}"'.format(p) for p in old)))
    old = [p.parent for p in scan(globs[2:]) if p not in out and any(s in _text(p) for s in LEGACY)]
    if old:
        print("Old devteam Hermes skills found. Remove them with: rm -r {}".format(
            " ".join('"{}"'.format(p) for p in old)))


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not AGENTS_DIR.is_dir():
        print("No agents/ directory found at {}".format(AGENTS_DIR), file=sys.stderr)
        return 1
    role_files = sorted(AGENTS_DIR.glob("*.md"))
    if not role_files:
        print("No role files in agents/", file=sys.stderr)
        return 1
    roles = [parse_role_file(p) for p in role_files]  # a SystemExit here aborts before any write
    skills = {p.parent.name: with_marker(p.read_text(encoding="utf-8"), "skills/{}/SKILL.md".format(p.parent.name))
              for p in sorted(SKILLS_DIR.glob("*/SKILL.md"))}
    rendered = render_project(roles, skills)
    if "--check" in args:
        return check(rendered)

    written = write(rendered)
    remove_stale(rendered, PROJECT_GLOBS, rel, report_unmanaged=True)
    print("Synced {} role(s) + {} skill(s) -> {} files ({} changed)".format(
        len(roles), len(skills), len(rendered), len(written)))
    for p in written:
        print("  {}".format(rel(p)))
    if "--user" in args:
        install_user(roles, skills)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
