import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

from helpers import REPO, make_repo, write


def load_hook():
    loader = importlib.machinery.SourceFileLoader(
        "pre_push", os.path.join(REPO, ".githooks", "pre-push"))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("pre_push", loader))
    with mock.patch.object(sys, "dont_write_bytecode", True):
        loader.exec_module(module)
    return module


hook = load_hook()
PUBLIC = "https://github.com/owner/repo.git"
TEMPLATE = "https://github.com/Salmusawi/agent-tyson"
ZERO = "0" * 40


def answer(private):
    body = json.dumps({"private": private}).encode("utf-8")
    return mock.Mock(return_value=io.BytesIO(body))


def failure(code):
    error = urllib.error.HTTPError("url", code, "no", {}, None)
    return mock.Mock(side_effect=error)


class PrePushTest(unittest.TestCase):
    def setUp(self):
        self.root, self.remote, self.env, self.git = make_repo(self)
        self.base = self.head()
        # No network, even on a bug.
        self.env["GIT_ALLOW_PROTOCOL"] = "file"
        patcher = mock.patch.dict(os.environ, self.env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)

    def head(self):
        return self.git("rev-parse", "HEAD").stdout.strip()

    def commit(self, name, text="x\n"):
        write(self.root, name, text)
        self.git("add", "-A")
        self.git("commit", "-qm", name)
        return self.head()

    def push(self, url, urlopen=None, local=None, remote=None, name="origin"):
        """Run the hook as git would. Return (exit code, stderr)."""
        line = "refs/heads/main %s refs/heads/main %s\n" % (
            local or self.head(), remote or self.base)
        urlopen = urlopen or mock.Mock(side_effect=AssertionError("network"))
        with mock.patch.object(hook.urllib.request, "urlopen", urlopen), \
                mock.patch.object(sys, "stdin", io.StringIO(line)), \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            code = hook.main(["pre-push", name, url])
        return code, errors.getvalue()

    def assert_refused(self, result, text):
        code, errors = result
        self.assertEqual(code, 1, errors)
        self.assertIn(text, errors)
        self.assertEqual(len(errors.splitlines()), 1, errors)

    def test_public_repository_is_refused(self):
        self.commit("memory/notes.md")
        urlopen = answer(False)
        self.assert_refused(self.push(PUBLIC, urlopen), "public GitHub repository")
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "https://api.github.com/repos/owner/repo")
        self.assertFalse(request.has_header("Authorization"))
        self.assertEqual(urlopen.call_args[1]["timeout"], 10)

    def test_private_repository_is_allowed(self):
        self.commit("memory/notes.md")
        for url in (PUBLIC, "https://user@github.com/owner/repo/",
                    "ssh://git@github.com/owner/repo.git/",
                    "git@github.com:owner/repo.git"):
            for urlopen in (failure(404), answer(True)):
                self.assertEqual(self.push(url, urlopen), (0, ""), url)
                self.assertEqual(urlopen.call_args[0][0].full_url,
                                 "https://api.github.com/repos/owner/repo", url)

    def test_errors_and_odd_answers_are_refused(self):
        self.commit("memory/notes.md")
        offline = mock.Mock(side_effect=urllib.error.URLError("offline"))
        for urlopen in (offline, failure(403), failure(500), answer(None),
                        mock.Mock(return_value=io.BytesIO(b"<html>"))):
            self.assert_refused(self.push(PUBLIC, urlopen), "could not be checked")

    def test_other_hosts_are_refused_without_asking_github(self):
        self.commit("memory/notes.md")
        for url in ("https://gitlab.com/owner/repo",
                    "https://github.com.evil.example/owner/repo",
                    "https://github.com@evil.example/owner/repo",
                    "https://evil.example\\@github.com/owner/repo",
                    "https://evil.example#@github.com/owner/repo",
                    "https://gİthub.com/owner/repo",
                    "http://github.com/owner/repo",
                    "https://github.com/owner/repo/extra",
                    "https://github.com/owner/..",
                    "git@github-alias:owner/repo.git",
                    "github.com.evil.example:owner/repo",
                    "ssh://git@ssh.github.com:443/owner/repo",
                    "git://github.com/owner/repo",
                    "file://server/share/repo",
                    "ext::git %s /tmp/repo", ""):
            self.assert_refused(self.push(url), "not a local folder")

    def test_local_destinations_are_allowed(self):
        self.commit("memory/notes.md")
        for url in (self.remote, "file://" + self.remote,
                    "file://localhost/repo.git", "../remote.git", "./a:b"):
            self.assertEqual(self.push(url), (0, ""), url)

    def test_token_is_not_printed(self):
        self.commit("memory/notes.md")
        url = "https://me:secret-token@github.com/owner/repo"
        errors = self.push(url, answer(False))[1]
        self.assertNotIn("secret-token", errors)

    def test_which_files_are_personal(self):
        for name in ("memory/a.md", "playbooks/finance/state.md",
                     "skills/finance/x/SKILL.md", ".claude/skills/pdf/SKILL.md"):
            self.assertTrue(hook.is_personal(name), name)
        for name in ("playbooks/INDEX.md", "playbooks/_template/state.md",
                     "skills/.gitkeep", ".claude/skills/humanize-writing/SKILL.md",
                     ".claude/skills/i-have-adhd/a/b.md", "tools/check.py",
                     "docs/memory/a.md"):
            self.assertFalse(hook.is_personal(name), name)

    def test_template_flag_allows_only_the_template(self):
        self.commit("memory/notes.md", "new\n")
        self.git("config", "--local", "tyson.template", "true")
        for url in (TEMPLATE, "git@github.com:SALMUSAWI/Agent-Tyson.git",
                    "ssh://git@github.com/salmusawi/agent-tyson/"):
            self.assertEqual(self.push(url), (0, ""), url)  # No network.
        self.assert_refused(self.push("https://github.com/owner/repo", answer(False)),
                            "public GitHub repository")
        self.assert_refused(self.push("https://github.com/salmusawi/agent-tyson-x"),
                            "could not be checked")

    def test_template_url_without_flag_is_refused(self):
        self.commit("memory/notes.md", "new\n")
        self.assert_refused(self.push(TEMPLATE, answer(False)), "public GitHub repository")
        self.git("config", "--local", "tyson.template", "false")
        self.assert_refused(self.push(TEMPLATE, answer(False)), "public GitHub repository")

    def test_global_template_flag_does_not_count(self):
        self.commit("memory/notes.md", "new\n")
        config = os.path.join(os.path.dirname(self.root), "global.cfg")
        write(os.path.dirname(config), "global.cfg", "[tyson]\n\ttemplate = true\n")
        os.environ["GIT_CONFIG_GLOBAL"] = config
        self.assert_refused(self.push(TEMPLATE, answer(False)), "public GitHub repository")

    def test_code_only_push_is_allowed(self):
        self.commit("tools/new.py")
        self.commit("playbooks/_template/state.md")
        self.assertEqual(self.push(PUBLIC, answer(False)), (0, ""))

    def test_personal_file_removed_in_a_later_commit_is_refused(self):
        self.commit("memory/secret.md")
        self.git("rm", "-q", "memory/secret.md")
        self.git("commit", "-qm", "Remove")
        self.assert_refused(self.push(PUBLIC, answer(False)), "memory/secret.md")

    def test_new_branch_and_bare_url_check_all_commits(self):
        # The destination cannot be listed, so nothing is assumed to be there.
        self.commit("tools/new.py")
        self.assert_refused(
            self.push(PUBLIC, answer(False), remote=ZERO, name=PUBLIC),
            "personal files (2, such as 'memory/always-load.md')")

    def test_new_branch_skips_what_the_destination_has(self):
        self.commit("tools/new.py")
        with mock.patch.object(hook, "remote_tips", return_value=[self.base, "1" * 40]):
            self.assertEqual(self.push(PUBLIC, answer(False), remote=ZERO), (0, ""))

    def test_deletion_is_allowed(self):
        self.assertEqual(self.push(PUBLIC, answer(False), local=ZERO), (0, ""))

    def test_unlistable_push_is_refused(self):
        tree = self.git("rev-parse", "HEAD^{tree}").stdout.strip()
        for sha in (tree, "1" * 40):
            self.assert_refused(self.push(PUBLIC, answer(False), local=sha),
                                "could not list")

    def test_real_git_push_runs_the_hook(self):
        # ext:: is a remote helper the hook cannot verify, and needs no network.
        os.environ["GIT_ALLOW_PROTOCOL"] = self.env["GIT_ALLOW_PROTOCOL"] = "file:ext"
        self.git("config", "core.hooksPath", ".githooks")
        other = self.remote + "-other"
        self.git("init", "--bare", "-q", other)
        self.git("remote", "add", "other", "ext::git %s " + other)
        # Stale tracking ref: origin has the commit, the new destination does not.
        done = self.git("push", "other", "HEAD:main", ok=False)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("pre-push: refused", done.stderr)
        self.git("push", "-q", self.remote + "-other", "HEAD:main")
        self.commit("tools/new.py")
        self.git("push", "-q", "other", "HEAD:main")
        self.commit("memory/notes.md", "new\n")
        done = self.git("push", "other", "HEAD:main", ok=False)
        self.assertIn("personal files (1, such as 'memory/notes.md')", done.stderr)
        self.git("push", "-q", "origin", "HEAD")
