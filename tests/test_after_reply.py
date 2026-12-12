import json
import os
import shutil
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

    def other_computer(self):
        """A second clone of the same remote. Return (folder, git)."""
        base = os.path.dirname(self.root)
        other = os.path.join(base, "other")
        done = run(base, self.env, "git", "clone", "-q", self.remote, other)
        self.assertEqual(done.returncode, 0, done.stderr)

        def git(*args):
            done = run(other, self.env, "git", *args)
            self.assertEqual(done.returncode, 0, done.stderr)
            return done

        git("config", "user.name", "Test Owner")
        git("config", "user.email", "test")
        git("config", "core.hooksPath", ".githooks")
        git("config", "tyson.autopush", "true")
        return other, git

    def start_session(self, root):
        done = run(root, self.env, "python3", "tools/after_reply.py", "--pull")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout) if done.stdout else None

    def read(self, root, name="memory/notes.md"):
        with open(os.path.join(root, name), encoding="utf-8") as handle:
            return handle.read()

    def save_fact(self, root, text, name="memory/notes.md"):
        write(root, name, text)
        done = run(root, self.env, "python3", "tools/after_reply.py", stdin="{}")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)["systemMessage"] if done.stdout else None

    def test_session_start_gets_the_other_computers_facts(self):
        self.enable()
        other, _ = self.other_computer()
        self.assertIsNone(self.save_fact(self.root, "# Notes\nLikes tea.\n"))
        self.assertIsNone(self.start_session(other))
        self.assertEqual(self.read(other), "# Notes\nLikes tea.\n")

    def test_session_start_leaves_a_dirty_or_disabled_clone_alone(self):
        other, git = self.other_computer()
        self.enable()
        self.assertIsNone(self.save_fact(self.root, "new\n"))
        git("config", "tyson.autopush", "false")
        self.assertIsNone(self.start_session(other))
        self.assertEqual(self.read(other), "# Notes\n")
        git("config", "tyson.autopush", "true")
        write(other, "untracked.txt", "mine\n")
        self.assertIsNone(self.start_session(other))
        self.assertEqual(self.read(other), "# Notes\n")

    def test_session_start_warns_when_it_cannot_pull(self):
        self.enable()
        self.git("remote", "set-url", "origin", self.remote + "-missing")
        self.assertIn("git pull failed", self.start_session(self.root)["systemMessage"])

    def test_rejected_push_rebases_and_succeeds(self):
        self.enable()
        other, _ = self.other_computer()
        self.assertIsNone(self.save_fact(other, "other\n", "skills/a/b.md"))
        write(self.root, "tools/check.py", self.read(self.root, "tools/check.py")
              + "# mine\n")
        self.assertIsNone(self.save_fact(self.root, "# Notes\nmine\n"))
        self.assertEqual(self.head(), self.remote_head())
        self.assertEqual(self.read(self.root, "skills/a/b.md"), "other\n")
        self.assertTrue(self.read(self.root, "tools/check.py").endswith("# mine\n"))
        self.assertEqual(self.git("stash", "list").stdout, "")

    def test_conflicting_edit_aborts_and_loses_nothing(self):
        self.enable()
        other, _ = self.other_computer()
        self.assertIsNone(self.save_fact(other, "theirs\n"))
        theirs = self.remote_head()
        write(self.root, "staged.txt", "staged\n")
        self.git("add", "staged.txt")
        self.assertIn("clash", self.save_fact(self.root, "ours\n"))
        self.assertEqual(self.read(self.root), "ours\n")
        self.assertEqual(self.git("show", "HEAD:memory/notes.md").stdout, "ours\n")
        self.assertEqual(self.remote_head(), theirs)
        status = self.git("status", "--porcelain").stdout
        self.assertEqual(status, "A  staged.txt\n")
        self.assertTrue(self.git("symbolic-ref", "-q", "HEAD").stdout)
        self.assertEqual(self.git("stash", "list").stdout, "")

    def test_uncommitted_change_that_clashes_is_restored(self):
        self.enable()
        other, git = self.other_computer()
        write(other, "tools/check.py", "theirs\n")
        git("commit", "-qam", "Their tool")
        git("push", "-q", "origin", "HEAD")
        write(self.root, "tools/check.py", "ours\n")
        # The hook runs check.py, so call save() alone.
        done = run(self.root, self.env, "python3", "-c",
                   "import sys; sys.path.insert(0, 'tools'); import after_reply; "
                   "open('memory/notes.md', 'w').write('mine\\n'); "
                   "print(after_reply.save())")
        self.assertIn("uncommitted changes clash", done.stdout, done.stderr)
        self.assertEqual(self.read(self.root, "tools/check.py"), "ours\n")
        self.assertEqual(self.read(self.root), "mine\n")
        self.assertEqual(self.git("status", "--porcelain").stdout, " M tools/check.py\n")
        self.assertEqual(self.git("stash", "list").stdout, "")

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

    def test_moved_skill_is_saved_with_its_old_copy_removed(self):
        self.enable()
        self.assertIsNone(self.hook())  # No .claude/skills folder: no error.
        for name in ("pdf", "docx"):
            write(self.root, ".claude/skills/%s/SKILL.md" % name, "skill\n")
            write(self.root, ".claude/skills/%s/extra.txt" % name, "more\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "Install")
        os.makedirs(os.path.join(self.root, "skills/docs"))
        # One moved by hand, one with git mv, which stages the removal.
        shutil.move(os.path.join(self.root, ".claude/skills/pdf"),
                    os.path.join(self.root, "skills/docs/pdf"))
        self.git("mv", ".claude/skills/docx", "skills/docs/docx")
        self.assertIsNone(self.hook())
        self.assertEqual(self.git("status", "--porcelain").stdout, "")
        self.assertEqual(self.head(), self.remote_head())
        self.assertEqual(self.git("ls-files", ".claude/skills").stdout, "")
        self.assertEqual(self.git("ls-files", "skills/docs").stdout.split(),
                         ["skills/docs/docx/SKILL.md", "skills/docs/docx/extra.txt",
                          "skills/docs/pdf/SKILL.md", "skills/docs/pdf/extra.txt"])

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
            start = hooks["SessionStart"][0]["hooks"][1]
            self.assertEqual(start["timeout"], 45)
            self.assertIn("--pull", start["command"])
            pulled = run(sub, env, "sh", "-c", start["command"])
            self.assertEqual((pulled.returncode, pulled.stdout), (0, ""), pulled.stderr)
            self.assertEqual(len(done.stdout.splitlines()), 1)
            self.assertIn("Never secrets", done.stdout)
            self.assertIn("playbooks/INDEX.md", done.stdout)
