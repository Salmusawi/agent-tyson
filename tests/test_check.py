import os
import unittest

from helpers import REPO, isolated_env, run, temp_dir, write

import check


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)
        self.add("AGENTS.md", "# A\n\n## Load every chat\n- playbooks/a.md\n")
        self.add("playbooks/a.md", "# a\n")

    def add(self, name, text):
        write(self.root, name, text)

    def problems(self):
        return check.check(self.root)

    def test_clean(self):
        self.assertEqual(self.problems(), [])

    def test_line_limit(self):
        self.add("README.md", "x\n" * 60)
        self.assertEqual(self.problems(), [])
        self.add("README.md", "x\n" * 61)
        self.assertEqual(self.problems(), ["README.md: 61 lines (limit 60)"])

    def test_archive_files_have_no_line_limit(self):
        self.add("memory/archive/tasks.md", "x\n" * 61)
        self.add("playbooks/b/archive/2026/old.md", "x\n" * 61)
        self.assertEqual(self.problems(), [])
        self.add("docs/archive.md", "x\n" * 61)
        self.assertEqual(self.problems(), ["docs/archive.md: 61 lines (limit 60)"])

    def test_broken_pointers(self):
        self.add("playbooks/a.md", "## Load when coding\n- playbooks/no.md\n- /etc/hosts\n- ~/no-such-file-x\n")
        self.assertEqual(len(self.problems()), 3)
        self.assertIn("playbooks/a.md: broken pointer `playbooks/no.md`", self.problems())

    def test_home_pointer(self):
        home = temp_dir(self)
        write(home, "shared.md", "ok\n")
        self.add("playbooks/a.md", "## Load\n- ~/shared.md\n")
        env = isolated_env(home)
        done = run(self.root, env, "python3", os.path.join(REPO, "tools/check.py"), self.root)
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_prose_and_code_are_not_pointers(self):
        self.add("playbooks/a.md", "## Load\n- read the file when needed\n```\n- no.md\n```\n"
                                   "## Notes\n- no.md\n")
        self.assertEqual(self.problems(), [])

    def test_index_bullets_need_load_heading(self):
        for name in ("PLAYBOOK.md", "INDEX.md"):
            self.add("docs/" + name, "## Other\n- playbooks/a.md\n")
        self.add("AGENTS.md", "## Load\n- playbooks/a.md\n## Other\n- playbooks/a.md\n")
        self.assertEqual(len(self.problems()), 3)
        self.assertTrue(all("not under a `## Load`" in p for p in self.problems()))

    def test_orphans(self):
        for name in ("playbooks/b.md", "setup/c.md", "memory/d.md"):
            self.add(name, "x\n")
        self.assertEqual(self.problems(), [
            "%s: not reachable from AGENTS.md" % n
            for n in ("memory/d.md", "playbooks/b.md", "setup/c.md")])

    def test_reachable_through_chain(self):
        self.add("playbooks/a.md", "## Load\n- memory/INDEX.md\n")
        self.add("memory/INDEX.md", "## Load\n- memory/d.md\n- playbooks/a.md\n")
        self.add("memory/d.md", "x\n")
        self.assertEqual(self.problems(), [])

    def test_nested_always_load_list_is_followed(self):
        self.add("AGENTS.md", "## Load every chat\n- memory/always-load.md\n")
        self.add("memory/always-load.md", "## Load every chat\n\n- playbooks/a.md\n")
        self.assertEqual(self.problems(), [])
        self.add("memory/always-load.md", "## Load every chat\n\n- gone.md\n")
        self.assertEqual(self.problems(), [
            "memory/always-load.md: broken pointer `gone.md`",
            "playbooks/a.md: not reachable from AGENTS.md"])

    def test_template_and_archive_exemptions(self):
        self.add("playbooks/_template/PLAYBOOK.md", "## Load\n- playbooks/<name>/x.md\n")
        self.add("memory/archive/old.md", "x\n")
        self.assertEqual(self.problems(), [])
        self.add("playbooks/_template/PLAYBOOK.md", "x\n" * 61)
        self.add("memory/archive/old.md", "## Load\n- gone.md\n")
        self.assertEqual(len(self.problems()), 2)

    def test_skipped_places(self):
        long = "x\n" * 99
        for name in (".git/x.md", ".hive/x.md", ".claude/skills/i-have-adhd/SKILL.md", ".agents/x.md",
                     "skills/t/s/SKILL.md"):
            self.add(name, long)
        outside = temp_dir(self)
        write(outside, "long.md", long)
        os.symlink(outside, os.path.join(self.root, "linked"))
        os.symlink(os.path.join(outside, "long.md"), os.path.join(self.root, "link.md"))
        self.assertEqual(self.problems(), [])

    def test_worktrees_are_skipped(self):
        self.add(".claude/worktrees/w/x.md", "x\n" * 99)
        self.assertEqual(self.problems(), [])

    def test_nested_fences(self):
        for text in ("````\n```\n- no.md\n```\n````\n", "~~~\n```\n- no.md\n~~~\n",
                     "```\n```py\n- no.md\n```\n", "```a```\n"):
            self.add("playbooks/a.md", "## Load\n" + text)
            self.assertEqual(self.problems(), [], text)
        self.add("playbooks/a.md", "## Load\n```\nx\n````\n- no.md\n")
        self.assertEqual(self.problems(), ["playbooks/a.md: broken pointer `no.md`"])

    def test_profile_answers_are_not_pointers(self):
        with open(os.path.join(REPO, "memory/profile.md"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        text = "".join(line + "\n" + ("- coding\n" if line.startswith("## ") else "")
                       for line in lines if not line.startswith("Status:"))
        self.add("AGENTS.md", "## Load\n- playbooks/a.md\n- memory/profile.md\n")
        self.add("memory/profile.md", text)
        self.assertEqual(self.problems(), [])

    def test_answered_profile_must_not_say_not_set_up(self):
        self.add("AGENTS.md", "## Load\n- playbooks/a.md\n- memory/profile.md\n")
        blank = "# Profile\n\nStatus: not set up\n\n## Name and work\n\n## Topics\n"
        self.add("memory/profile.md", blank)
        self.assertEqual(self.problems(), [])
        self.add("memory/profile.md", blank + "\n- coding\n")
        self.assertEqual(self.problems(), [
            "memory/profile.md: has answers but says `Status: not set up` "
            "(see setup/first-run.md)"])
        for status in ("set up 2026-12-12", "skipped"):
            self.add("memory/profile.md", blank.replace("not set up", status) + "- coding\n")
            self.assertEqual(self.problems(), [], status)

    def test_exit_codes(self):
        script = os.path.join(REPO, "tools/check.py")
        env = isolated_env(self.root)
        self.assertEqual(run(self.root, env, "python3", script, self.root).returncode, 0)
        self.add("playbooks/b.md", "x\n")
        done = run(self.root, env, "python3", script, self.root)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout, "playbooks/b.md: not reachable from AGENTS.md\n")
