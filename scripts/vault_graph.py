#!/usr/bin/env python3
"""Build an Obsidian-style backlinks index + graph.json from the vault's [[wikilinks]] and #tags.

Stdlib only — lets the team's knowledge graph work even without Obsidian installed. Obsidian
renders the same links/tags natively; this just makes them queryable from scripts/agents too.
Links and tags inside code are ignored; frontmatter `tags: [a, b]` count as tags.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
CODE = re.compile(r"```.*?```|~~~.*?~~~|`[^`\n]*`", re.S)
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
FM_TAGS = re.compile(r"^tags:\s*\[(.*?)\]", re.M)
WIKI = re.compile(r"(!?)\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|[^\]\n]*)?\]\]")
TAG = re.compile(r"(?<![\w/])#([a-zA-Z][\w/-]+)")


def target(raw):
    """[[path/Note.md\\|alias]] -> 'Note': drop the path, an escaped-pipe backslash and '.md'."""
    t = raw.strip().rstrip("\\").strip().rsplit("/", 1)[-1]
    return t[:-3] if t.lower().endswith(".md") else t


def main():
    if not VAULT.is_dir():
        print("no vault/ found")
        return
    notes, by_lower = {}, {}
    for p in sorted(VAULT.rglob("*.md")):
        if p.name in ("Backlinks.md",):
            continue
        if p.stem.lower() in by_lower:  # Obsidian links by name, so a second note with it is unreachable
            print("vault_graph: duplicate note name %s ignored (%s)" % (p.stem, p.relative_to(ROOT)), file=sys.stderr)
            continue
        by_lower[p.stem.lower()] = p.stem
        text = p.read_text(encoding="utf-8", errors="replace")
        fm = FRONTMATTER.match(text)
        body = CODE.sub("", text[fm.end():] if fm else text)
        fm_tags = FM_TAGS.search(fm.group(1)) if fm else None
        tags = [t.strip().strip("\"'").lstrip("#") for t in fm_tags.group(1).split(",")] if fm_tags else []
        links = []
        for bang, raw in WIKI.findall(body):
            t = target(raw)
            if t and not (bang and "." in t):  # skip ![[image.png]]-style embeds; .md was stripped above
                links.append(t)
        notes[p.stem] = {"path": str(p.relative_to(ROOT)), "tags": sorted(set(tags + TAG.findall(body)) - {""}),
                         "links": links}

    edges, unresolved = set(), set()
    for name, n in notes.items():
        resolved = []
        for link in n["links"]:
            to = by_lower.get(link.lower())
            if to is None:
                to = link
                unresolved.add(link)
            edges.add((name, to))
            resolved.append(to)
        n["links"] = sorted(set(resolved))

    backlinks = {}
    for src, dst in edges:
        backlinks.setdefault(dst, set()).add(src)
    graph = {
        "nodes": sorted(set(notes) | {dst for _, dst in edges}),
        "edges": [{"from": a, "to": b} for a, b in sorted(edges)],
        "tags": sorted({t for n in notes.values() for t in n["tags"]}),
        "notes": notes,
        "unresolved": sorted(unresolved),
    }
    (VAULT / "graph.json").write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")

    lines = ["---", "tags: [generated]", "---", "# Backlinks (generated)", ""]
    for dst in sorted(backlinks):
        lines.append("- [[%s]] ← %s" % (dst, ", ".join("[[%s]]" % s for s in sorted(backlinks[dst]))))
    (VAULT / "Backlinks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("vault_graph: %d notes, %d nodes, %d links, %d tags, %d unresolved" % (
        len(notes), len(graph["nodes"]), len(edges), len(graph["tags"]), len(unresolved)))


if __name__ == "__main__":
    main()
