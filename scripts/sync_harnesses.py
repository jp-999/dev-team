#!/usr/bin/env python3
"""Regenerate harness-specific agent files from the canonical definitions in agents/.

Single source of truth: agents/*.md (Claude Code subagent format + extra metadata).
This script generates:
  - .claude/agents/<name>.md   (Claude Code subagents)
  - .claude/skills/<name>/SKILL.md  (Claude Code skills)

Pure standard library; runs on Python 3.9+.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / "agents"
CLAUDE_DIR = ROOT / ".claude" / "agents"
SKILLS_DIR = ROOT / "skills"
CLAUDE_SKILLS_DIR = ROOT / ".claude" / "skills"

CLAUDE_KEYS = ["name", "description", "tools", "model"]


def split_frontmatter(text):
    """Return (meta_dict, body) from a markdown file with YAML-ish frontmatter."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    fm_lines = []
    i = 1
    while i < len(lines) and lines[i].strip() != "---":
        fm_lines.append(lines[i])
        i += 1
    body = "\n".join(lines[i + 1:]).lstrip("\n")
    meta = {}
    for ln in fm_lines:
        s = ln.strip()
        if not s or s.startswith("#") or ":" not in ln:
            continue
        key, _, val = ln.partition(":")
        key, val = key.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [x.strip().strip("\"'") for x in inner.split(",")] if inner else []
            meta[key] = [x for x in items if x]
        else:
            meta[key] = val.strip("\"'")
    return meta, body


def _as_str(v):
    return ", ".join(v) if isinstance(v, list) else v


def to_claude(meta, body):
    out = ["---"]
    for k in CLAUDE_KEYS:
        v = meta.get(k)
        if not v:
            continue
        if k in ("description",):
            out.append('{}: "{}"'.format(k, _as_str(v).replace('"', "'")))
        else:
            out.append("{}: {}".format(k, _as_str(v)))
    out.append("---")
    return "\n".join(out) + "\n\n" + body.rstrip() + "\n"


def install_user():
    """Install the generated agents, skills, and a /devteam command into ~/.claude (user scope),
    so Claude Code can use the whole team from any project. Run after the project sync."""
    home = Path.home() / ".claude"
    agents_d, skills_d, cmds_d = home / "agents", home / "skills", home / "commands"
    for d in (agents_d, skills_d, cmds_d):
        d.mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(CLAUDE_DIR.glob("*.md")):
        dest = agents_d / f.name
        dest.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        out.append(dest)
    if SKILLS_DIR.is_dir():
        for skill in sorted(SKILLS_DIR.glob("*/SKILL.md")):
            d = skills_d / skill.parent.name
            if d.exists():
                continue  # preserve an already-installed skill (e.g. the graphify engine's)
            d.mkdir(parents=True, exist_ok=True)
            (d / "SKILL.md").write_text(skill.read_text(encoding="utf-8"), encoding="utf-8")
            out.append(d / "SKILL.md")
    cmd = (
        "---\n"
        "description: Run the AI dev team pipeline on a request\n"
        "argument-hint: [what to build]\n"
        "---\n"
        "Act as the **orchestrator-pm** of the AI dev team.\n\n"
        "Read the operating manual and pipeline first (absolute paths):\n"
        "- {root}/AGENTS.md\n"
        "- {root}/workflow/SOP.md\n"
        "- {root}/workflow/blackboard/chapters.md  (squads x chapters matrix)\n\n"
        "The roles are installed as subagents (orchestrator-pm, architect, designer, developer, "
        "reviewer, qa, integrator) — dispatch each phase to the matching one with the Task tool. "
        "Seed a `.devteam/` blackboard from {root}/workflow/blackboard/ if absent, drive the "
        "pipeline, enforce the gates, and keep state.json + log.md current.\n\n"
        "Requirement:\n$ARGUMENTS\n"
    ).format(root=str(ROOT))
    (cmds_d / "devteam.md").write_text(cmd, encoding="utf-8")
    out.append(cmds_d / "devteam.md")
    print("Installed to {} (user scope):".format(home))
    for p in out:
        print("  {}".format(p))


def main():
    if not AGENTS_DIR.is_dir():
        print("No agents/ directory found at {}".format(AGENTS_DIR), file=sys.stderr)
        return 1
    CLAUDE_DIR.mkdir(parents=True, exist_ok=True)

    written = []
    role_files = sorted(AGENTS_DIR.glob("*.md"))
    if not role_files:
        print("No role files in agents/", file=sys.stderr)
        return 1

    for path in role_files:
        meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
        name = _as_str(meta.get("name") or path.stem)

        claude_path = CLAUDE_DIR / "{}.md".format(name)
        claude_path.write_text(to_claude(meta, body), encoding="utf-8")
        written.append(claude_path)


    # Skills: install canonical skills/<name>/SKILL.md into Claude Code's skills dir.
    skill_count = 0
    if SKILLS_DIR.is_dir():
        for skill in sorted(SKILLS_DIR.glob("*/SKILL.md")):
            dest_dir = CLAUDE_SKILLS_DIR / skill.parent.name
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / "SKILL.md"
            dest.write_text(skill.read_text(encoding="utf-8"), encoding="utf-8")
            written.append(dest)
            skill_count += 1

    print("Synced {} role(s) + {} skill(s) -> {} files".format(len(role_files), skill_count, len(written)))
    for p in written:
        print("  {}".format(p.relative_to(ROOT)))

    if "--user" in sys.argv:
        install_user()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
