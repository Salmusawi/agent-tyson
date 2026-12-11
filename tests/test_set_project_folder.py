import contextlib
import io
import json
import os
import unittest

from helpers import temp_dir, write

import set_project_folder as tool


class SetProjectFolderTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)
        self.folder = temp_dir(self)

    def call(self, folder=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return tool.main(["x", folder or self.folder], root=self.root)

    def read(self, name):
        with open(os.path.join(self.root, name), encoding="utf-8") as handle:
            return handle.read()

    def test_creates_both_files_once(self):
        self.assertEqual(self.call(), 0)
        first = (self.read(".claude/settings.local.json"), self.read(".codex/config.toml"))
        self.assertEqual(json.loads(first[0]),
                         {"permissions": {"additionalDirectories": [self.folder]}})
        self.assertEqual(first[1], 'sandbox_mode = "workspace-write"\n\n'
                         '[sandbox_workspace_write]\nwritable_roots = ["%s"]\n' % self.folder)
        self.assertEqual(self.call(), 0)
        self.assertEqual((self.read(".claude/settings.local.json"),
                          self.read(".codex/config.toml")), first)

    def test_merges_claude_settings(self):
        write(self.root, ".claude/settings.local.json", json.dumps({
            "model": "m", "permissions": {"allow": ["A"], "additionalDirectories": ["/one"]}}))
        self.call()
        data = json.loads(self.read(".claude/settings.local.json"))
        self.assertEqual(data["model"], "m")
        self.assertEqual(data["permissions"]["allow"], ["A"])
        self.assertEqual(data["permissions"]["additionalDirectories"], ["/one", self.folder])

    def test_merges_codex_config(self):
        write(self.root, ".codex/config.toml",
              '# keep\nmodel = "m"\n\n[sandbox_workspace_write]\nnetwork_access = true\n'
              "writable_roots = [\n  '/one',\n]\n\n[tui]\nx = 1\n")
        self.assertEqual(self.call(), 0)
        text = self.read(".codex/config.toml")
        for kept in ("# keep", 'model = "m"', "network_access = true", "[tui]\nx = 1"):
            self.assertIn(kept, text)
        self.assertIn("writable_roots = ['/one', \"%s\"]" % self.folder, text)
        self.assertTrue(text.startswith('sandbox_mode = "workspace-write"\n'))

    def test_adds_section_before_nothing_else_changes(self):
        write(self.root, ".codex/config.toml", 'model = "m"\n[tui]\nx = 1')
        self.call()
        self.assertEqual(self.read(".codex/config.toml"),
                         'sandbox_mode = "workspace-write"\nmodel = "m"\n[tui]\nx = 1\n\n'
                         '[sandbox_workspace_write]\nwritable_roots = ["%s"]\n' % self.folder)

    def test_leaves_files_it_cannot_edit(self):
        for text in ('sandbox_mode = "read-only"\n',
                     'default_permissions = ":workspace"\n',
                     'sandbox_workspace_write.writable_roots = ["/one"]\n',
                     'sandbox_workspace_write = { network_access = true }\n',
                     '[sandbox_workspace_write]\nwritable_roots = [ # note\n "/one" ]\n',
                     'x = """\n[sandbox_workspace_write]\n"""\n'):
            write(self.root, ".codex/config.toml", text)
            self.assertEqual(self.call(), 1, text)
            self.assertEqual(self.read(".codex/config.toml"), text)

    def test_leaves_broken_json(self):
        write(self.root, ".claude/settings.local.json", "{oops")
        self.assertEqual(self.call(), 1)
        self.assertEqual(self.read(".claude/settings.local.json"), "{oops")

    def test_missing_folder(self):
        self.assertEqual(self.call(os.path.join(self.folder, "no")), 1)
        self.assertEqual(os.listdir(self.root), [])
