import json
import os
import shutil
import unittest

from helpers import REPO, isolated_env, run, temp_dir, write


class LoadIdentity(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)
        shutil.copytree(os.path.join(REPO, "tools"), os.path.join(self.root, "tools"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        for name, words in (("finance", "budget\nsalary\n"), ("career", "resume\n")):
            write(self.root, "playbooks/%s/PLAYBOOK.md" % name, "## Identity\nI am %s.\n" % name)
            write(self.root, "playbooks/%s/triggers.txt" % name, words)

    def hook(self, **event):
        event.setdefault("session_id", "s1")
        event.setdefault("hook_event_name", "UserPromptSubmit")
        done = run(self.root, isolated_env(self.root), "python3",
                   os.path.join(self.root, "tools/load_identity.py"), stdin=json.dumps(event))
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_trigger_word_loads_once_per_chat(self):
        self.assertIn("I am finance.", self.hook(prompt="Help with my Budgets"))
        self.assertEqual(self.hook(prompt="and my salary?"), "")
        self.assertIn("I am finance.", self.hook(prompt="salary", session_id="s2"))

    def test_prefix_always_loads(self):
        self.hook(prompt="budget")
        self.assertIn("I am finance.", self.hook(prompt="Finance: hello"))

    def test_quiet_without_a_match(self):
        self.assertEqual(self.hook(prompt="budgetary resumed"), "")

    def test_compaction_loads_again_but_resume_does_not(self):
        self.hook(prompt="resume")
        self.hook(hook_event_name="SessionStart", source="resume")
        self.assertEqual(self.hook(prompt="resume"), "")
        self.hook(hook_event_name="SessionStart", source="compact")
        self.assertIn("I am career.", self.hook(prompt="resume"))

    def test_tool_blocks_do_not_trigger_a_playbook(self):
        for tag in ("system-reminder", "task-notification", "local-command-stdout"):
            text = "<%s>\nPlease resume the budget\n</%s>\nhello" % (tag, tag)
            self.assertEqual(self.hook(prompt=text), "", tag)
        self.assertIn("I am career.", self.hook(
            prompt="<system-reminder>budget</system-reminder>\nPlease resume"))
        self.assertIn("I am finance.", self.hook(
            prompt="<system-reminder>x</system-reminder>\nfinance: hi"))
        self.assertIn("I am finance.", self.hook(
            prompt="<system-reminder>x</system-reminder>\nbudget", session_id="s9"))

    def test_output_stays_under_the_hook_limit(self):
        for name in ("finance", "career"):
            write(self.root, "playbooks/%s/PLAYBOOK.md" % name, "x" * 6000)
        out = self.hook(prompt="budget and resume")
        self.assertLess(len(out), 9500)
        self.assertIn("read playbooks/finance/PLAYBOOK.md", out)

    def test_bad_input_is_ignored(self):
        done = run(self.root, isolated_env(self.root), "python3",
                   os.path.join(self.root, "tools/load_identity.py"), stdin="nonsense")
        self.assertEqual((done.returncode, done.stdout), (0, ""))
