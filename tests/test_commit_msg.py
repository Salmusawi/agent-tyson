import unittest

from helpers import make_repo, write

MESSAGE = """Change notes

Body line.

\U0001F916 Generated with [Claude Code](https://claude.com/claude-code)
Generated with Codex
Co-Authored-By: Claude <bot>
co-authored-by: Copilot <bot>
Co-authored-by: Helper Bot <anthropic>
Co-authored-by: OpenAI <bot>
Co-Authored-By: Human Helper <helper>
"""


class CommitMsgTest(unittest.TestCase):
    def setUp(self):
        self.root, _, _, self.git = make_repo(self)
        self.git("config", "core.hooksPath", ".githooks")
        write(self.root, "memory/notes.md", "changed\n")
        self.git("add", "-A")

    def message(self):
        return self.git("log", "-1", "--format=%B").stdout.strip()

    def test_strips_ai_lines_and_keeps_human(self):
        self.git("commit", "-qm", MESSAGE)
        self.assertEqual(self.message(),
                         "Change notes\n\nBody line.\n\nCo-Authored-By: Human Helper <helper>")

    def test_owner_accepted(self):
        self.git("config", "tyson.owner", "Test Owner")
        self.git("commit", "-qm", "ok")
        self.assertEqual(self.message(), "ok")

    def test_wrong_author_rejected(self):
        self.git("config", "tyson.owner", "Test Owner")
        done = self.git("commit", "-qm", "no", "--author", "Other <other>", ok=False)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('the author is "Other"', done.stderr)
        self.assertEqual(self.message(), "Start")

    def test_wrong_committer_rejected(self):
        self.git("config", "tyson.owner", "Test Owner")
        self.git("config", "user.name", "Other")
        done = self.git("commit", "-qm", "no", "--author", "Test Owner <test>", ok=False)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('the committer is "Other"', done.stderr)
