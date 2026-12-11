#!/usr/bin/env python3
"""Give Claude Code and Codex access to a project folder.

Usage: python3 tools/set_project_folder.py <path>

Writes only .claude/settings.local.json and .codex/config.toml (git-ignored).
Existing settings are kept. A file that cannot be edited safely is left alone.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECTION = "[sandbox_workspace_write]"
STRING = r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\''
ROOTS = re.compile(
    r"^[ \t]*writable_roots[ \t]*=[ \t]*\[(?P<items>(?:\s|,|%s)*)\]" % STRING, re.M)


class Refused(Exception):
    pass


def claude_settings(text, folder):
    """Return the new settings.local.json text."""
    try:
        data = json.loads(text) if text.strip() else {}
        permissions = data.setdefault("permissions", {})
        folders = permissions.setdefault("additionalDirectories", [])
        if not isinstance(folders, list):
            raise Refused("permissions.additionalDirectories is not a list")
    except (ValueError, AttributeError, TypeError):
        raise Refused("the file is not a valid JSON settings object")
    if folder not in folders:
        folders.append(folder)
    return json.dumps(data, indent=2) + "\n"


def codex_config(text, folder):
    """Return the new config.toml text, editing only the two keys we need."""
    if '"""' in text or "'''" in text:
        raise Refused("it uses multi-line strings")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    if re.search(r"^[ \t]*(default_permissions\b|\[+[ \t]*permissions\b)", code, re.M):
        raise Refused("it uses permission profiles, which cannot be mixed with sandbox settings")

    table = re.search(r"^[ \t]*\[", text, re.M)
    top_end = table.start() if table else len(text)
    top, tables = text[:top_end], text[top_end:]
    mode = re.search(r"^[ \t]*sandbox_mode[ \t]*=[ \t]*[\"']([^\"'\n]*)[\"']", top, re.M)
    if mode and mode.group(1) == "danger-full-access":
        return text
    if mode and mode.group(1) != "workspace-write":
        raise Refused('it sets sandbox_mode = "%s"' % mode.group(1))
    if not mode:
        if re.search(r"^[ \t]*[\"']?sandbox_mode\b", top, re.M):
            raise Refused("it sets sandbox_mode in a form this script does not read")
        top = 'sandbox_mode = "workspace-write"\n' + top

    quoted = json.dumps(folder, ensure_ascii=False)
    headers = list(re.finditer(r"^[ \t]*\[sandbox_workspace_write\][ \t]*(#.*)?$", tables, re.M))
    mentions = [line for line in code.splitlines() if "sandbox_workspace_write" in line]
    if len(mentions) != len(headers) or len(headers) > 1:
        raise Refused("it defines sandbox_workspace_write in a form this script does not edit")
    if not headers:
        gap = "" if not (top + tables).strip() else "\n"
        if tables and not tables.endswith("\n"):
            tables += "\n"
        if top and not top.endswith("\n"):
            top += "\n"
        return top + tables + gap + "%s\nwritable_roots = [%s]\n" % (SECTION, quoted)

    start = headers[0].end()
    following = re.search(r"^[ \t]*\[[^\]\n]*\][ \t]*(#.*)?$", tables[start:], re.M)
    end = start + following.start() if following else len(tables)
    body = tables[start:end]
    found = ROOTS.search(body)
    if not found:
        if "writable_roots" in body:
            raise Refused("its writable_roots list is in a form this script does not edit")
        body = "\nwritable_roots = [%s]" % quoted + body
    else:
        items = re.findall(STRING, found.group("items"))
        values = [json.loads(i) if i[0] == '"' else i[1:-1] for i in items]
        if folder not in values:
            items.append(quoted)
            body = (body[:found.start("items")] + ", ".join(items)
                    + body[found.end("items"):])
    return top + tables[:start] + body + tables[end:]


def update(path, edit, folder):
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    new = edit(text, folder)
    if new != text:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(new)


def main(argv, root=ROOT):
    if len(argv) != 2:
        print("usage: python3 tools/set_project_folder.py <path>")
        return 2
    folder = os.path.abspath(os.path.expanduser(argv[1]))
    if not os.path.isdir(folder):
        print("not a folder: %s" % folder)
        return 1
    status = 0
    for name, edit in ((".claude/settings.local.json", claude_settings),
                       (".codex/config.toml", codex_config)):
        try:
            update(os.path.join(root, name), edit, folder)
            print("%s: %s is allowed" % (name, folder))
        except (Refused, OSError, ValueError) as error:
            print("%s: not changed, because %s. Add %s by hand." % (name, error, folder))
            status = 1
    if status == 0:
        print("Restart Claude Code or Codex. Codex reads this file only if you trust this folder.")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv))
