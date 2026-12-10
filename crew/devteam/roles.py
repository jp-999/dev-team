"""Load the canonical role definitions from agents/*.md.

This is the single source of truth shared with Claude Code and Hermes, and the one strict
frontmatter parser (`parse_role_file`) that scripts/sync_harnesses.py imports too. Pure standard
library so it can be imported without CrewAI installed (used by `--plan` and the sync).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
AGENTS_DIR = REPO_ROOT / "agents"
BLACKBOARD_TEMPLATES = REPO_ROOT / "workflow" / "blackboard"

REQUIRED = ("name", "profile", "description", "goal", "model", "track", "chapter", "order",
            "tools", "reads", "writes", "handoff_to")
LIST_KEYS = ("reads", "writes", "handoff_to", "skills")
ALLOWED = {
    "model": ("opus", "sonnet", "haiku", "inherit"),
    "track": ("orchestration", "build", "design", "quality", "delivery", "enablement"),
    "chapter": ("product", "design", "architecture", "engineering", "quality", "platform", "enablement"),
}
# Blackboard files several roles write; they never become CrewAI task context.
SHARED = {"log.md", "state.json", "memory.md", "approvals.md", "chapters.md"}

_KEY_LINE = re.compile(r"([A-Za-z0-9_-]+):(?:[ \t]+(.*))?")
_ITEM = re.compile(r"[A-Za-z0-9._-]+")
_COMMENT = re.compile(r"(^|[ \t]+)#.*$")


@dataclass
class Role:
    name: str
    profile: str
    goal: str
    description: str
    backstory: str
    model: str = "inherit"
    track: str = ""
    order: int = 99
    reads: List[str] = field(default_factory=list)
    writes: List[str] = field(default_factory=list)
    handoff_to: List[str] = field(default_factory=list)

    @property
    def artifact(self) -> str:
        """Primary blackboard file this role writes."""
        return self.writes[0] if self.writes else "{}.md".format(self.name)


def parse_role_file(path) -> Tuple[Dict[str, object], str]:
    """Strict one-line frontmatter parser shared by the CrewAI engine and scripts/sync_harnesses.py.
    Returns (meta, body); raises SystemExit("<path>:<line>: <problem>") on anything else."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    close = next((i for i in range(1, len(lines)) if lines[i] == "---"), None)
    if not lines or lines[0] != "---" or close is None:
        raise SystemExit("{}:1: missing frontmatter; start the file with '---' and close it with '---'".format(path))

    def fail(n, problem):
        raise SystemExit("{}:{}: {}".format(path, n, problem))

    unsupported = "unsupported frontmatter; use one-line values or [a, b] lists"
    meta: Dict[str, object] = {}
    where: Dict[str, int] = {}
    for n, ln in enumerate(lines[1:close], start=2):
        if not ln.strip() or ln.startswith("#"):
            continue
        m = _KEY_LINE.fullmatch(ln)
        if "\\" in ln or ln[0] in " \t" or ln.startswith("- ") or not m:
            fail(n, unsupported)
        key, val = m.group(1), (m.group(2) or "").strip()
        if key not in REQUIRED and key != "skills":
            fail(n, "unknown key '{}'".format(key))
        if key in meta:
            fail(n, "duplicate key '{}'".format(key))
        if val[:1] == "[":
            val = _COMMENT.sub("", val)
            if not val.endswith("]"):
                fail(n, unsupported)
            inner = val[1:-1].strip()
            items = [x.strip() for x in inner.split(",")] if inner else []
            items = [x[1:-1] if len(x) > 1 and x[0] == x[-1] and x[0] in "\"'" else x for x in items]
            if not all(_ITEM.fullmatch(x) for x in items):
                fail(n, unsupported)
            parsed: object = items
        elif val[:1] in ("\"", "'"):
            end = val.find(val[0], 1)
            if end < 0 or _COMMENT.sub("", val[end + 1:]).strip():
                fail(n, unsupported)
            parsed = val[1:end]
        elif val[:1] and val[0] in "|>{&*!@`":  # block scalars (">", "|-", ">2"...), flow maps, anchors, tags
            fail(n, unsupported)
        else:
            parsed = _COMMENT.sub("", val).strip()
        if parsed == "":
            fail(n, "empty value for '{}'".format(key))
        if isinstance(parsed, list) != (key in LIST_KEYS):
            fail(n, unsupported)
        meta[key], where[key] = parsed, n

    for key in REQUIRED:
        if key not in meta:
            raise SystemExit("{}: missing required key '{}'".format(path, key))
    stem = Path(path).stem
    if not re.fullmatch(r"[a-z0-9-]+", str(meta["name"])) or meta["name"] != stem:
        fail(where["name"], "name must match [a-z0-9-]+ and equal the file name '{}'".format(stem))
    for key, allowed in ALLOWED.items():
        if meta[key] not in allowed:
            fail(where[key], "{} must be one of: {}".format(key, ", ".join(allowed)))
    if not re.fullmatch(r"[0-9]+", str(meta["order"])):
        fail(where["order"], "order must be an integer")
    meta["order"] = int(str(meta["order"]))
    if not meta["writes"] and meta["track"] != "enablement":
        fail(where["writes"], "writes must list at least one file unless track is enablement")
    meta.setdefault("skills", [])
    body = "\n".join(lines[close + 1:]).lstrip("\n")
    return meta, body


def load_roles(agents_dir: Path = AGENTS_DIR) -> List[Role]:
    """Parse every agents/*.md into a Role, sorted by their `order` field."""
    roles: List[Role] = []
    for path in sorted(agents_dir.glob("*.md")):
        meta, body = parse_role_file(path)
        roles.append(
            Role(
                name=meta["name"],
                profile=meta["profile"],
                goal=meta["goal"],
                description=meta["description"],
                backstory=body.strip(),
                model=meta["model"],
                track=meta["track"],
                order=meta["order"],
                reads=meta["reads"],
                writes=meta["writes"],
                handoff_to=meta["handoff_to"],
            )
        )
    roles.sort(key=lambda r: r.order)
    return roles


def context_names(roles: List[Role]) -> Dict[str, List[str]]:
    """CrewAI task context from frontmatter: for each role, the earlier roles that produce a file it
    reads (shared files excluded), de-duplicated, in list order."""
    producer: Dict[str, str] = {}
    for r in roles:
        for f in r.writes:
            if f not in SHARED:
                producer.setdefault(f, r.name)
    out: Dict[str, List[str]] = {}
    for i, r in enumerate(roles):
        wanted = {producer[f] for f in r.reads if f in producer}
        out[r.name] = [x.name for x in roles[:i] if x.name in wanted]
    return out
