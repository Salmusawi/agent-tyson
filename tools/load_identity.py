#!/usr/bin/env python3
"""UserPromptSubmit and SessionStart hook for Claude Code and Codex.

When a message starts with `<playbook>:` or contains one of the words in
playbooks/<name>/triggers.txt, print that PLAYBOOK.md so it lands in the chat.
Each playbook is printed once per chat, and again after compaction or clear.
Always exits 0.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Claude Code replaces hook output over 10,000 characters with a short preview.
LIMIT = 9000


def playbooks():
    base = os.path.join(ROOT, "playbooks")
    if not os.path.isdir(base):
        return []
    return [n for n in sorted(os.listdir(base))
            if n != "_template" and os.path.isfile(os.path.join(base, n, "PLAYBOOK.md"))]


def read(*parts):
    try:
        with open(os.path.join(ROOT, *parts), encoding="utf-8-sig", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


# Text the tools add around the user's words.
INJECTED = re.compile(r"<(system-reminder|task-notification|local-command-[\w-]+)"
                      r"(?:\s[^>]*)?>.*?</\1\s*>", re.S | re.I)


def matches(prompt):
    """Playbooks named by a `name:` prefix first, then by trigger words."""
    prompt = INJECTED.sub(" ", prompt)
    names = playbooks()
    prefix = re.match(r"\s*([\w-]+):", prompt)
    forced = [n for n in names if prefix and n.lower() == prefix.group(1).lower()]
    found = []
    for name in names:
        words = [w.strip() for w in read("playbooks", name, "triggers.txt").splitlines()]
        if name not in forced and any(
                w and not w.startswith("#") and re.search(
                    r"(?<!\w)%s(s|es)?(?!\w)" % re.escape(w), prompt, re.I)
                for w in words):
            found.append(name)
    return forced, found


def state_path(session):
    safe = re.sub(r"[^A-Za-z0-9_-]", "", str(session))[:100]
    return os.path.join(ROOT, ".cache", "identity", safe) if safe else None


def run(event):
    path = state_path(event.get("session_id", ""))
    if event.get("hook_event_name") == "SessionStart":
        if event.get("source") in ("compact", "clear") and path and os.path.exists(path):
            os.remove(path)
        return ""
    forced, found = matches(str(event.get("prompt", "")))
    seen = []
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            seen = handle.read().split()
    output, added = [], []
    # A forced playbook is printed again even if this chat already has it.
    for name in forced + [n for n in found if n not in seen]:
        block = ("Playbook `%s` applies. Follow its identity below and start your "
                 "reply with [%s]. AGENTS.md rules still come first.\n\n%s"
                 % (name, name, read("playbooks", name, "PLAYBOOK.md")))
        if sum(map(len, output)) + len(block) > LIMIT:
            output.append("Playbook `%s` also applies: read playbooks/%s/PLAYBOOK.md "
                          "before answering." % (name, name))
            continue
        output.append(block)
        added.append(name)
    if path and added:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("".join(n + "\n" for n in added))
    return "\n".join(output)


def main():
    try:
        event = json.load(sys.stdin)
        text = run(event if isinstance(event, dict) else {})
        if text:
            print(text)
    except Exception:  # A hook must never break the session.
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
