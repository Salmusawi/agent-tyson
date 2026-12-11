#!/usr/bin/env python3
"""Stop hook for Claude Code and Codex.

1. Run check.py. On problems, ask the model to fix them (once per turn).
2. Commit and push memory and playbook changes, only if this clone has
   core.hooksPath = .githooks and tyson.autopush = true.

Always exits 0. Output, if any, is one JSON object.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVED = ("memory", "playbooks", "skills", "setup", "AGENTS.md", "IDENTITY.md")
BUSY = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
# The public template. Personal memory must never be pushed there.
TEMPLATE = re.compile(
    r"(^|[/@.])github\.com(:\d*)?[:/]+salmusawi/agent-tyson(\.git)?/*$", re.I)
MARKER = re.compile(r"^\+(<{7}|>{7})( |\r?$)", re.M)


def git(*args, timeout=30, quiet=False):
    """Run git in ROOT. Return (ok, output). Never prompts."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        # A quiet call has no pipes, so a stuck ssh child cannot hang us.
        done = subprocess.run(
            ["git", "-C", ROOT] + list(args), env=env, timeout=timeout,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL if quiet else subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True)
    except (OSError, subprocess.SubprocessError):
        return False, ""
    output = (done.stdout or b"").decode("utf-8", "replace").rstrip("\n")
    return done.returncode == 0, output


def autosave_enabled():
    if git("config", "--local", "--bool", "tyson.autopush")[1] != "true":
        return False
    hooks = git("config", "--path", "core.hooksPath")[1]
    top = git("rev-parse", "--show-toplevel")[1]
    if not hooks or not top or os.path.realpath(top) != os.path.realpath(ROOT):
        return False
    return os.path.realpath(os.path.join(ROOT, hooks)) == os.path.realpath(
        os.path.join(ROOT, ".githooks"))


def save():
    """Commit and push. Return a warning, or None."""
    if not autosave_enabled() or not git("symbolic-ref", "-q", "HEAD")[0]:
        return None
    for name in BUSY:
        path = git("rev-parse", "--git-path", name)[1]
        if os.path.exists(os.path.join(ROOT, path)):
            return None
    if git("ls-files", "-u")[1]:
        return "Autosave: skipped because of unresolved merge conflicts."
    changed = [p for p in SAVED if git("status", "--porcelain", "--", p)[1]]
    if changed:
        if not git("add", "-A", "--", *changed)[0]:
            return "Autosave: git add failed. Changes are still on disk."
        diff = git("diff", "--cached", "--no-color", "--no-ext-diff",
                   "--no-textconv", "--", *changed)[1]
        if MARKER.search(diff):
            git("reset", "-q", "--", *changed)
            return "Autosave: skipped because of conflict markers. Changes are still on disk."
        if not (git("commit", "-m", "Save memory and playbook changes", "--", *changed)[0]):
            return "Autosave: git commit failed. Changes are still on disk."
    branch = git("symbolic-ref", "--short", "HEAD")[1]
    ok, ahead = git("rev-list", "--count", "refs/remotes/origin/%s..HEAD" % branch)
    if ok and ahead == "0":
        return None
    urls = git("remote", "get-url", "--push", "--all", "origin")[1]
    if any(TEMPLATE.search(url) for url in urls.splitlines()):
        return ("Autosave: not pushed. origin is the public template. "
                "Set origin to your own private repository.")
    if not git("push", "origin", "HEAD", timeout=45, quiet=True)[0]:
        return "Autosave: git push failed. Run `git push origin HEAD` to see why."
    return None


def run(event):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import check
    problems = check.check(ROOT)
    again = bool(event.get("stop_hook_active"))
    if problems and not again:
        return {"decision": "block", "reason":
                "tools/check.py found problems. Fix them, then finish:\n" + "\n".join(problems)}
    warnings = []
    if problems:
        warnings.append("tools/check.py still reports: " + "; ".join(problems))
    warning = save()
    if warning:
        warnings.append(warning)
    return {"systemMessage": " ".join(warnings)} if warnings else None


def main():
    try:
        try:
            event = json.load(sys.stdin)
        except ValueError:
            event = {}
        result = run(event if isinstance(event, dict) else {})
        if result:
            print(json.dumps(result))
    except Exception as error:  # A hook must never break the session.
        print(json.dumps({"systemMessage": "after_reply.py failed: %s" % error}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
