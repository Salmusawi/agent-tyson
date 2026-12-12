import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check  # noqa: E402


class SkillFolders(unittest.TestCase):
    def test_added_skills_may_be_long_but_pointers_are_checked(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "skills/finance/tax"))
            with open(os.path.join(root, "skills/finance/tax/SKILL.md"), "w") as f:
                f.write("line\n" * 200)
            with open(os.path.join(root, "AGENTS.md"), "w") as f:
                f.write("## Load when taxes\n- skills/finance/tax/SKILL.md\n")
            self.assertEqual(check.check(root), [])
            os.remove(os.path.join(root, "skills/finance/tax/SKILL.md"))
            self.assertEqual(len(check.check(root)), 1)

    def test_added_skill_must_leave_claude_skills(self):
        with tempfile.TemporaryDirectory() as root:
            def add(path):
                os.makedirs(os.path.join(root, path))
                open(os.path.join(root, path, "SKILL.md"), "w").close()
            add(".claude/skills/i-have-adhd")
            add(".claude/skills/humanize-writing")
            self.assertEqual(check.check(root), [])
            add(".claude/skills/budget")
            add("skills/finance/budget")  # A copy does not count.
            self.assertEqual(check.check(root), [
                ".claude/skills/budget: move it to skills/<topic>/ (see setup/add-skill.md)"])
            os.remove(os.path.join(root, ".claude/skills/budget/SKILL.md"))
            self.assertEqual(check.check(root), [])


if __name__ == "__main__":
    unittest.main()
