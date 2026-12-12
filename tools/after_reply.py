#!/usr/bin/env python3
"""Stop and SessionStart hook for Claude Code and Codex.

Stop: run check.py. On problems, ask the model to fix them (once per turn).
Then commit and push memory and playbook changes. If another computer pushed
first, rebase on its commits and push again.
SessionStart (--pull): get the other computer's commits, fast-forward only.

Git is used only if this clone has core.hooksPath = .githooks and
tyson.autopush = true. Always exits 0. Output, if any, is one JSON object.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVED = ("memory", "playbooks", "skills", ".claude/skills", "setup", "AGENTS.md", "IDENTITY.md")
BUSY = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
# The public template. Personal memory must never be pushed there.
TEMPLATE = re.compile(
    r"(^|[/@.])github\.com(:\d*)?[:/]+salmusawi/agent-tyson(\.git)?/*$", re.I)
MARKER = re.compile(r"^\+(<{7}|>{7})( |\r?$)", re.M)
PUSH_FAILED = "Autosave: git push failed. Run `git push origin HEAD` to see why."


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


def busy():
    """A merge, rebase or similar is in progress."""
    return any(os.path.exists(os.path.join(ROOT, git("rev-parse", "--git-path", name)[1]))
               for name in BUSY)


def push():
    return git("push", "origin", "HEAD", timeout=45, quiet=True)[0]


def pull():
    """Fast-forward a clean branch from origin. Return a warning, or None."""
    if not autosave_enabled() or not git("symbolic-ref", "-q", "HEAD")[0] or busy():
        return None
    ok, changed = git("status", "--porcelain")
    if not ok or changed:
        return None
    branch = git("symbolic-ref", "--short", "HEAD")[1]
    if not git("rev-parse", "-q", "--verify", "refs/remotes/origin/" + branch)[0]:
        return None  # Never pushed, so there is nothing to get.
    # The timeout stays inside the hook's 45 seconds.
    if not git("pull", "--ff-only", "--no-rebase", "origin", branch,
               timeout=30, quiet=True)[0]:
        return ("Autosave: git pull failed, so memory may be out of date. "
                "Run `git pull --ff-only origin %s` to see why." % branch)
    return None


def rebase_and_push(branch):
    """After a failed push, move our commits onto origin's. Return a warning, or None."""
    upstream = "refs/remotes/origin/" + branch
    if not git("fetch", "origin", timeout=30, quiet=True)[0]:
        return PUSH_FAILED
    ok, behind = git("rev-list", "--count", "HEAD.." + upstream)
    if not ok or behind == "0":
        return PUSH_FAILED  # Not rejected for being behind.
    before = git("rev-parse", "HEAD")[1]
    stash = git("rev-parse", "-q", "--verify", "refs/stash")[1]
    # --rebase-merges keeps merge commits and the fixes made in them.
    if not git("rebase", "--autostash", "--rebase-merges", upstream, quiet=True)[0]:
        git("rebase", "--abort", quiet=True)
        if busy():
            return "Autosave: not pushed. A rebase is unfinished: run `git rebase --abort`."
        return ("Autosave: not pushed. Your changes clash with newer ones on origin. "
                "Your files are unchanged. Run `git pull --rebase` to resolve this.")
    if git("ls-files", "-u")[1]:
        # The rebase worked but uncommitted changes did not fit back on top.
        # Git kept them in a new stash, so it is safe to go back and restore them.
        kept = git("rev-parse", "-q", "--verify", "refs/stash")[1]
        if (kept and kept != stash and git("reset", "-q", "--hard", before)[0]
                and (git("stash", "pop", "-q", "--index")[0]
                     or git("stash", "pop", "-q")[0])):
            return ("Autosave: not pushed. Your uncommitted changes clash with newer "
                    "ones on origin. Your files are unchanged.")
        return ("Autosave: not pushed. Resolve the conflicts. Your uncommitted "
                "changes are also in `git stash list`.")
    return None if push() else PUSH_FAILED


def save():
    """Commit and push. Return a warning, or None."""
    if not autosave_enabled() or not git("symbolic-ref", "-q", "HEAD")[0] or busy():
        return None
    if git("ls-files", "-u")[1]:
        return "Autosave: skipped because of unresolved merge conflicts."
    changed = [p for p in SAVED if git("status", "--porcelain", "--", p)[1]]
    if changed:
        # git add fails on a path that is gone from both disk and index, such as
        # a folder moved with git mv. Its removal is already staged.
        known = [p for p in changed if os.path.exists(os.path.join(ROOT, p))
                 or git("ls-files", "--", p)[1]]
        if known and not git("add", "-A", "--", *known)[0]:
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
    return None if push() else rebase_and_push(branch)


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
        if "--pull" in sys.argv[1:]:
            warning = pull()
            result = {"systemMessage": warning} if warning else None
        else:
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
