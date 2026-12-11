import json
import os
import unittest

from helpers import REPO, make_repo, run, write


class AfterReplyTest(unittest.TestCase):
    def setUp(self):
        self.root, self.remote, self.env, self.git = make_repo(self)

    def hook(self, active=False):
        done = run(self.root, self.env, "python3", "tools/after_reply.py",
                   stdin=json.dumps({"stop_hook_active": active}))
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout) if done.stdout else None

    def enable(self):
        self.git("config", "core.hooksPath", ".githooks")
        self.git("config", "tyson.autopush", "true")

    def head(self, *where):
        return self.git(*where, "rev-parse", "HEAD").stdout

    def remote_head(self):
        return self.git("--git-dir", self.remote, "rev-parse", "HEAD").stdout

    def test_does_nothing_without_both_settings(self):
        write(self.root, "memory/notes.md", "# Notes\nnew\n")
        before = self.head()
        for key, value in ((None, None), ("core.hooksPath", ".githooks"),
                           ("tyson.autopush", "true")):
            if key:
                self.git("config", key, value)
            self.assertIsNone(self.hook())
            self.assertEqual(self.head(), before)
            self.git("config", "--unset", "core.hooksPath", ok=False)
        self.assertIn("memory/notes.md", self.git("status", "--porcelain").stdout)

    def test_other_hooks_path_does_nothing(self):
        self.enable()
        self.git("config", "core.hooksPath", "elsewhere")
        write(self.root, "memory/notes.md", "changed\n")
        before = self.head()
        self.hook()
        self.assertEqual(self.head(), before)

    def test_commits_and_pushes_only_saved_paths(self):
        self.enable()
        write(self.root, "memory/notes.md", "# Notes\nnew\n")
        write(self.root, "other.txt", "mine\n")
        write(self.root, "staged.txt", "mine\n")
        self.git("add", "staged.txt")
        self.assertIsNone(self.hook())
        self.assertEqual(self.head(), self.remote_head())
        names = self.git("show", "--name-only", "--format=", "HEAD").stdout.split()
        self.assertEqual(names, ["memory/notes.md"])
        status = self.git("status", "--porcelain").stdout
        self.assertIn("A  staged.txt", status)
        self.assertIn("?? other.txt", status)

    def test_problems_go_back_once(self):
        self.enable()
        write(self.root, "memory/orphan.md", "x\n")
        before = self.head()
        result = self.hook()
        self.assertEqual(result["decision"], "block")
        self.assertIn("memory/orphan.md: not reachable", result["reason"])
        self.assertEqual(self.head(), before)
        result = self.hook(active=True)
        self.assertNotIn("decision", result)
        self.assertIn("memory/orphan.md", result["systemMessage"])
        self.assertEqual(self.head(), self.remote_head())

    def test_push_failure_is_a_warning_and_is_retried(self):
        self.enable()
        self.git("remote", "set-url", "origin", self.remote + "-missing")
        write(self.root, "memory/notes.md", "changed\n")
        self.assertIn("push failed", self.hook()["systemMessage"])
        self.git("remote", "set-url", "origin", self.remote)
        self.assertIsNone(self.hook())
        self.assertEqual(self.head(), self.remote_head())

    def test_rejected_commit_is_a_warning(self):
        self.enable()
        self.git("config", "tyson.owner", "Someone Else")
        write(self.root, "memory/notes.md", "changed\n")
        self.assertIn("commit failed", self.hook()["systemMessage"])

    def test_hook_commands_work_from_a_subdirectory(self):
        sub = os.path.join(self.root, "memory")
        write(self.root, "memory/orphan.md", "x\n")
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.root)
        for name in (".claude/settings.json", ".codex/hooks.json"):
            with open(os.path.join(REPO, name), encoding="utf-8") as handle:
                hooks = json.load(handle)["hooks"]
            stop = hooks["Stop"][0]["hooks"][0]["command"]
            done = run(sub, env, "sh", "-c", stop, stdin="{}")
            self.assertEqual(json.loads(done.stdout)["decision"], "block", done.stderr)
            prompt = hooks["UserPromptSubmit"][0]["hooks"][0]["command"]
            done = run(sub, env, "sh", "-c", prompt)
            self.assertEqual(len(done.stdout.splitlines()), 1)
            self.assertIn("Never secrets", done.stdout)
