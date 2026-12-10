#!/usr/bin/env python3
"""Offline tests for scripts/sync_harnesses.py (unittest, standard library only).

Every test runs the sync from a temp copy of agents/, skills/, scripts/ and crew/devteam/{__init__,roles}.py
with HOME and HERMES_HOME pointed at temp dirs, so the real ~/.claude and ~/.hermes are never touched.

    python3 scripts/test_sync_harnesses.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SRC / "crew"))
from devteam.roles import parse_role_file  # noqa: E402

MARK = "<!-- devteam:generated from "
DELIVERY = ["orchestrator-pm", "architect", "designer", "developer", "reviewer", "qa", "integrator"]


def marked(src, body="copied, then edited by hand\n"):
    """A file whose first line after the frontmatter is the sync's marker for `src`."""
    return "---\nname: x\n---\n{0}{1} by scripts/sync_harnesses.py; edit {1}, not this file -->\n{2}".format(
        MARK, src, body)


class SyncHarnessesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="devteam-sync-test-")).resolve()  # the sync's ROOT is resolved too
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.root = self.tmp / "repo"
        for d in ("agents", "skills", "scripts"):
            shutil.copytree(str(SRC / d), str(self.root / d), ignore=shutil.ignore_patterns("__pycache__"))
        (self.root / "crew" / "devteam").mkdir(parents=True)
        for f in ("__init__.py", "roles.py"):
            shutil.copy(str(SRC / "crew" / "devteam" / f), str(self.root / "crew" / "devteam" / f))
        self.home = self.tmp / "home"
        self.hermes = self.tmp / "hermes"
        self.home.mkdir()
        self.hermes.mkdir()

    def sync(self, *args, code=0, hermes=None):
        env = dict(os.environ, HOME=str(self.home), HERMES_HOME=str(hermes or self.hermes),
                   PYTHONDONTWRITEBYTECODE="1")
        p = subprocess.run([sys.executable, str(self.root / "scripts" / "sync_harnesses.py")] + list(args),
                           cwd=str(self.tmp), env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def tree(self, *bases):
        return {str(p): p.read_bytes() for b in bases for p in sorted(b.rglob("*")) if p.is_file()}

    def roles(self):
        return [parse_role_file(p) for p in sorted((self.root / "agents").glob("*.md"))]

    def edit(self, rel, old, new):
        p = self.root / rel
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_idempotent_and_check(self):
        self.sync()
        gen = (self.root / ".claude", self.root / ".hermes")
        first = self.tree(*gen)
        self.assertIn("(0 changed)", self.sync())
        self.assertEqual(first, self.tree(*gen))
        n = 2 * len(self.roles()) + 1 + 2 * len(list((self.root / "skills").glob("*/SKILL.md")))
        self.assertIn("up to date: {} files".format(n), self.sync("--check"))

        self.edit("agents/developer.md", "\n---\n", "\n---\nAn unsynced edit.\n")
        out = self.sync("--check", "--user", code=1)
        self.assertIn("changed: .claude/agents/developer.md", out)
        self.assertIn("changed: .hermes/skills/devteam/devteam-developer/SKILL.md", out)
        self.assertEqual(2, out.count("changed: "))  # a body edit touches only that role's two copies
        self.assertEqual(first, self.tree(*gen))  # --check writes nothing
        self.assertEqual([], list(self.home.iterdir()))  # and ignores --user

    def test_generated_content(self):
        self.sync()
        for meta, body in self.roles():
            name = meta["name"]
            line = "> Reads: {} · Writes: {} · Suggested next: {}".format(
                *(", ".join(meta[k]) or "none" for k in ("reads", "writes", "handoff_to")))
            handoff = meta["track"] != "enablement" and name != "orchestrator-pm"
            claude = (self.root / ".claude" / "agents" / (name + ".md")).read_text(encoding="utf-8")
            hermes = (self.root / ".hermes" / "skills" / "devteam" / ("devteam-" + name) / "SKILL.md").read_text(
                encoding="utf-8")
            for text in (claude, hermes):
                fm, rest = text.split("\n---\n", 1)
                self.assertTrue(rest.startswith(MARK + "agents/{}.md ".format(name)), name)
                self.assertEqual(1, text.count(line), name)
                self.assertEqual(handoff, "\nHANDOFF\nstatus: done | blocked | needs_approval\n" in text, name)
                self.assertTrue(text.endswith(body.rstrip() + "\n"), name)
            fm = claude.split("\n---\n", 1)[0]
            self.assertIn("\nname: {}\n".format(name), fm)
            self.assertIn("\ntools: {}\n".format(meta["tools"]), fm)
            self.assertEqual(bool(meta["skills"]), "\nskills: {}\n".format(", ".join(meta["skills"])) in fm + "\n")
            hfm = hermes.split("\n---\n", 1)[0]
            self.assertNotIn("\ntools:", hfm)
            self.assertNotIn("\nmodel:", hfm)

        pipeline = (self.root / ".hermes" / "skills" / "devteam" / "devteam" / "SKILL.md").read_text(encoding="utf-8")
        body = pipeline.split("\n---\n", 1)[1].strip().splitlines()
        self.assertLessEqual(len(body), 5)
        self.assertIn("Orchestration directive", pipeline)
        self.assertNotIn("devteam-architect", pipeline)

        for src in (self.root / "skills").glob("*/SKILL.md"):
            for dest in (self.root / ".claude" / "skills", self.root / ".hermes" / "skills" / "devteam"):
                lines = (dest / src.parent.name / "SKILL.md").read_text(encoding="utf-8").split("\n")
                at = [i for i, ln in enumerate(lines) if ln.startswith(MARK)]
                self.assertEqual(1, len(at))
                self.assertEqual("---", lines[at[0] - 1])
                del lines[at[0]]
                self.assertEqual(src.read_text(encoding="utf-8"), "\n".join(lines))

    def test_stale_cleanup(self):
        self.sync()
        mine = {
            ".claude/agents/mine.md": "my own agent\n",
            ".claude/skills/mine/SKILL.md": "my own skill\n",
            ".hermes/skills/devteam/mine/SKILL.md": "my own hermes skill\n",
            ".claude/commands/devteam.md": "my own command, with an old " + MARK + "x -->\n",
            ".claude/launch.json": "{}\n",
            # a generated file saved under another name, and a skill that only quotes the marker (D12)
            ".claude/agents/security-reviewer.md": marked("agents/reviewer.md"),
            ".claude/agents/devteam-reviewer.md": marked("agents/reviewer.md"),
            ".claude/skills/devteam-conventions/SKILL.md":
                "---\nname: devteam-conventions\n---\nNever hand-edit a file whose first body line starts with `"
                + MARK + "`.\n",
        }
        for rel, text in mine.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text, encoding="utf-8")
        (self.root / "agents" / "hr.md").rename(self.root / "agents" / "people.md")
        self.edit("agents/people.md", "\nname: hr\n", "\nname: people\n")
        shutil.rmtree(str(self.root / "skills" / "graphify"))

        out = self.sync()
        for rel in (".claude/agents/hr.md", ".hermes/skills/devteam/devteam-hr/SKILL.md",
                    ".claude/skills/graphify/SKILL.md", ".hermes/skills/devteam/graphify/SKILL.md"):
            self.assertIn("removed stale: " + rel, out)
            self.assertFalse((self.root / rel).exists(), rel)
        self.assertFalse((self.root / ".hermes/skills/devteam/devteam-hr").exists())
        self.assertTrue((self.root / ".claude/agents/people.md").is_file())
        for rel in (".claude/agents/mine.md", ".claude/agents/security-reviewer.md", ".claude/agents/devteam-reviewer.md",
                    ".claude/skills/devteam-conventions/SKILL.md"):
            self.assertIn("not managed (kept): " + rel, out)
        for rel, text in mine.items():
            self.assertEqual(text, (self.root / rel).read_text(encoding="utf-8"), rel)

        out = self.sync("--check")
        self.assertIn("not managed: .claude/skills/mine/SKILL.md", out)
        self.assertIn("not managed: .claude/agents/security-reviewer.md", out)
        (self.root / ".claude/agents/ghost.md").write_text(marked("agents/ghost.md"), encoding="utf-8")
        self.assertIn("orphan: .claude/agents/ghost.md", self.sync("--check", code=1))

    def test_user_install(self):
        (self.root / ".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n", encoding="utf-8")
        self.edit("agents/developer.md", "\n---\n", "\n---\nSee `workflow/SOP.md` and `AGENTS.md`.\n")
        agents = self.home / ".claude" / "agents"
        hermes = self.hermes / "skills" / "devteam"
        pre = {
            agents / "devteam-reviewer.md": "my own reviewer\n",
            agents / "reviewer.md": "old unprefixed copy\n",
            agents / "devteam-old.md": marked("agents/old.md"),
            agents / "devteam-security.md": marked("agents/reviewer.md"),
            self.home / ".claude" / "skills" / "my-ponytail" / "SKILL.md": marked("skills/ponytail/SKILL.md"),
            self.home / ".claude" / "commands" / "devteam.md": "Act as the **orchestrator-pm** of the AI dev team.\n",
            self.home / ".claude" / "skills" / "graphify" / "SKILL.md": "the graphify engine's own skill\n",
            hermes / "devteam-developer" / "SKILL.md": "> Generated from `agents/developer.md`. Old copy.\n",
            hermes / "devteam-researcher" / "SKILL.md": "> Generated from `agents/researcher.md`. Old copy.\n",
            # what the pre-marker installer copied: the skill source verbatim
            hermes / "ponytail" / "SKILL.md": (self.root / "skills" / "ponytail" / "SKILL.md").read_text(encoding="utf-8"),
        }
        for p, text in pre.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")

        out = self.sync("--user")
        root = str(self.root)
        self.assertIn("warning: {} is a git worktree; the user-level files will point at it".format(root), out)
        self.assertIn("skipped (exists, not generated by devteam): {}".format(agents / "devteam-reviewer.md"), out)
        self.assertIn('Old unprefixed devteam agents found. Remove them with: rm "{}"'.format(agents / "reviewer.md"), out)
        self.assertIn('Old devteam Hermes skills found. Remove them with: rm -r "{}"'.format(
            hermes / "devteam-researcher"), out)
        self.assertIn("removed stale: {}".format(agents / "devteam-old.md"), out)
        for p in (agents / "devteam-reviewer.md", agents / "reviewer.md", hermes / "devteam-researcher" / "SKILL.md",
                  self.home / ".claude" / "skills" / "graphify" / "SKILL.md", agents / "devteam-security.md",
                  self.home / ".claude" / "skills" / "my-ponytail" / "SKILL.md"):
            self.assertEqual(pre[p], p.read_text(encoding="utf-8"), p)
        self.assertNotIn("skipped (exists, not generated by devteam): {}".format(hermes / "ponytail" / "SKILL.md"), out)
        self.assertIn(MARK + "skills/ponytail/SKILL.md ", (hermes / "ponytail" / "SKILL.md").read_text(encoding="utf-8"))

        expected = {"devteam-{}.md".format(n) for n in DELIVERY} | {"devteam-reviewer.md", "reviewer.md",
                                                                    "devteam-security.md"}
        self.assertEqual(expected, {p.name for p in agents.iterdir()})
        for n in DELIVERY:
            text = (agents / "devteam-{}.md".format(n)).read_text(encoding="utf-8")
            if n != "reviewer":
                self.assertIn("\nname: devteam-{}\n".format(n), text)
                self.assertIn(MARK, text)
            self.assertIn(MARK, (hermes / "devteam-{}".format(n) / "SKILL.md").read_text(encoding="utf-8"))
        dev = (agents / "devteam-developer.md").read_text(encoding="utf-8")
        self.assertIn("See `{0}/workflow/SOP.md` and `{0}/AGENTS.md`.".format(root), dev)

        cmd = (self.home / ".claude" / "commands" / "devteam.md").read_text(encoding="utf-8")
        self.assertIn(MARK + "AGENTS.md ", cmd)
        self.assertIn("Read {0}/AGENTS.md and {0}/agents/orchestrator-pm.md, then follow".format(root), cmd)
        self.assertLessEqual(len(cmd.split("\n---\n", 1)[1].strip().splitlines()), 5)
        self.assertNotIn("architect", cmd)
        pointer = (hermes / "devteam" / "SKILL.md").read_text(encoding="utf-8")
        paths = ("resolve its repo paths (AGENTS.md, agents/, workflow/, scripts/, skills/) against {}; "
                 "`.devteam/` stays at the root of the current project.").format(root)
        self.assertIn(paths, pointer)
        self.assertIn(paths, cmd)  # the blackboard is never the clone's (SOP § Blackboard and ownership)
        self.assertTrue((self.home / ".claude" / "skills" / "ponytail" / "SKILL.md").is_file())
        self.assertTrue((hermes / "ponytail" / "SKILL.md").is_file())

        before = self.tree(self.home, self.hermes)
        self.assertIn("Installed (user scope): 0 of", self.sync("--user"))
        self.assertEqual(before, self.tree(self.home, self.hermes))

    def test_user_install_without_hermes(self):
        missing = self.tmp / "no-hermes"
        out = self.sync("--user", hermes=missing)
        self.assertIn("Hermes not found at {}; skipped".format(missing), out)
        self.assertFalse(missing.exists())
        self.assertTrue((self.home / ".claude" / "agents" / "devteam-developer.md").is_file())

    def test_bad_frontmatter_exits_with_file_line(self):
        dev = (self.root / "agents" / "developer.md").read_text(encoding="utf-8").split("\n")
        desc = next(i for i, ln in enumerate(dev) if ln.startswith("description:"))
        tools = next(i for i, ln in enumerate(dev) if ln.startswith("tools:"))
        bad = self.root / "agents" / "bad.md"

        folded = dev[:desc] + ["description: >", "  folded text"] + dev[desc + 1:]
        bad.write_text("\n".join(folded).replace("name: developer", "name: bad", 1), encoding="utf-8")
        out = self.sync(code=1)
        self.assertIn("bad.md:{}: unsupported frontmatter".format(desc + 1), out)
        self.assertFalse((self.root / ".claude").exists())  # nothing written

        blocklist = dev[:tools] + ["tools:", "  - Read", "  - Grep"] + dev[tools + 1:]
        bad.write_text("\n".join(blocklist).replace("name: developer", "name: bad", 1), encoding="utf-8")
        m = re.search(r"bad\.md:(\d+): (unsupported frontmatter|empty value for 'tools')", self.sync(code=1))
        self.assertTrue(m)
        self.assertIn(int(m.group(1)), (tools + 1, tools + 2))
        self.assertFalse((self.root / ".claude").exists())


if __name__ == "__main__":
    unittest.main()
