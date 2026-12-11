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

    def test_global_autopush_does_not_enable(self):
        config = os.path.join(os.path.dirname(self.root), "global")
        write(os.path.dirname(self.root), "global", "[tyson]\n\tautopush = true\n")
        self.env["GIT_CONFIG_GLOBAL"] = config
        self.git("config", "core.hooksPath", ".githooks")
        write(self.root, "memory/notes.md", "changed\n")
        before = self.head()
        self.assertIsNone(self.hook())
        self.assertEqual(self.head(), before)

    def test_pushes_current_branch_to_origin_not_upstream(self):
        self.enable()
        other = self.remote + "-other"
        self.git("init", "--bare", "-q", other)
        self.git("remote", "add", "other", other)
        self.git("checkout", "-qb", "work")
        self.git("push", "-qu", "other", "work")
        write(self.root, "memory/notes.md", "changed\n")
        self.assertIsNone(self.hook())
        pushed = self.git("--git-dir", self.remote, "rev-parse", "work").stdout
        self.assertEqual(pushed, self.head())
        self.assertNotEqual(
            self.git("--git-dir", other, "rev-parse", "work").stdout, pushed)

    def test_never_pushes_to_the_public_template(self):
        self.enable()
        self.env["GIT_ALLOW_PROTOCOL"] = "file"  # No network, even on a bug.
        write(self.root, "memory/notes.md", "changed\n")
        for url in ("https://github.com/Salmusawi/agent-tyson",
                    "https://github.com/salmusawi/Agent-Tyson.git/",
                    "https://user@github.com/Salmusawi/agent-tyson.git",
                    "git@github.com:Salmusawi/agent-tyson.git",
                    "ssh://git@github.com/Salmusawi/agent-tyson",
                    "ssh://git@ssh.github.com:443/Salmusawi/agent-tyson.git"):
            self.git("remote", "set-url", "origin", url)
            self.git("update-ref", "-d", "refs/remotes/origin/" +
                     self.git("symbolic-ref", "--short", "HEAD").stdout.strip(), ok=False)
            self.assertIn("public template", self.hook()["systemMessage"], url)
        # A private pushurl is fine, a template pushurl is not.
        self.git("remote", "set-url", "--push", "origin", self.remote)
        self.assertIsNone(self.hook())
        self.assertEqual(self.head(), self.remote_head())

    def test_template_pattern_spares_other_repositories(self):
        import after_reply
        for url in ("https://github.com/Salmusawi/agent-tyson-memory",
                    "git@github.com:Salmusawi/agent-tyson-memory.git",
                    "https://github.com/someone/agent-tyson",
                    "https://notgithub.com/Salmusawi/agent-tyson"):
            self.assertIsNone(after_reply.TEMPLATE.search(url), url)

    def test_unmerged_index_is_not_saved(self):
        self.enable()
        write(self.root, "memory/notes.md", "stashed\n")
        self.git("stash", "-q")
        write(self.root, "memory/notes.md", "committed\n")
        self.git("commit", "-qam", "Other change")
        self.git("stash", "pop", ok=False)
        before = self.head()
        self.assertIn("conflicts", self.hook()["systemMessage"])
        self.assertEqual(self.head(), before)
        self.assertTrue(self.git("ls-files", "-u").stdout)

    def test_conflict_markers_are_not_committed(self):
        self.enable()
        before = self.head()
        text = "<<<<<<< ours\na\n=======\nb\n>>>>>>> theirs\n"
        write(self.root, "memory/notes.md", text)
        self.assertIn("conflict markers", self.hook()["systemMessage"])
        self.assertEqual(self.head(), before)
        self.assertEqual(self.git("diff", "--cached", "--name-only").stdout, "")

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
            self.assertIn("playbooks/INDEX.md", done.stdout)
