#!/usr/bin/env python3
"""Check the Markdown knowledge folder. Usage: python3 tools/check.py [root]

Prints one `path: problem` line per problem. Exits 1 if there are any.
Symlinks are skipped.
"""
import os
import re
import sys

MAX_LINES = 60
INDEX_FILES = ("AGENTS.md", "PLAYBOOK.md", "INDEX.md")
REACHABLE_DIRS = ("playbooks", "setup", "memory")
SKIP_NAMES = (".git", ".hive")
SKIP_PATHS = (".claude/skills", ".claude/worktrees", ".agents", "skills")
TEMPLATE_DIR = "playbooks/_template/"
MAX_PLAYBOOK_CHARS = 4000  # Two must fit in one hook message.
CORE_SKILLS = ("i-have-adhd", "humanize-writing")
BULLET = re.compile(r"^\s*-\s+(\S+)\s*$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


def markdown_files(root):
    found = []
    for folder, dirs, files in os.walk(root):
        rel = os.path.relpath(folder, root).replace(os.sep, "/")
        prefix = "" if rel == "." else rel + "/"
        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_NAMES
            and prefix + d not in SKIP_PATHS
            and not os.path.islink(os.path.join(folder, d))
        )
        for name in sorted(files):
            if name.endswith(".md") and not os.path.islink(os.path.join(folder, name)):
                found.append(prefix + name)
    return found


def bullets(lines):
    """Yield (path, is_under_a_load_heading) for each bare bullet."""
    in_load = False
    fence = ""  # The marker that opened the current code block.
    for line in lines:
        found = FENCE.match(line)
        if fence:
            # Same character, at least as long, and nothing after it.
            if found and found.group(1).startswith(fence) and not found.group(2).strip():
                fence = ""
            continue
        if found and not (found.group(1)[0] == "`" and "`" in found.group(2)):
            fence = found.group(1)
            continue
        if line.startswith("# ") or line.startswith("## "):
            in_load = line.startswith("## Load")
            continue
        match = BULLET.match(line)
        if match:
            yield match.group(1), in_load


def resolve(root, pointer):
    """Return the file a pointer names, or None if the form is not allowed."""
    if pointer.startswith("~/"):
        return os.path.expanduser(pointer)
    if os.path.isabs(pointer):
        return None
    return os.path.join(root, pointer)


def is_archived(rel):
    return "archive" in rel.split("/")[:-1]


def unmoved_skills(root):
    """Added skills left in .claude/skills, where every chat loads them."""
    installed = os.path.join(root, ".claude", "skills")
    names = sorted(os.listdir(installed)) if os.path.isdir(installed) else []
    for name in names:
        if name not in CORE_SKILLS and os.path.isfile(os.path.join(installed, name, "SKILL.md")):
            yield ".claude/skills/%s: move it to skills/<topic>/ (see setup/add-skill.md)" % name


def playbook_problems(root):
    """Every playbook needs an identity and trigger words."""
    base = os.path.join(root, "playbooks")
    for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        main_file = os.path.join(base, name, "PLAYBOOK.md")
        if name == "_template" or not os.path.isfile(main_file):
            continue
        rel = "playbooks/%s/" % name
        with open(main_file, encoding="utf-8-sig", errors="replace") as handle:
            text = handle.read()
        if "## Identity" not in text.splitlines():
            yield rel + "PLAYBOOK.md: no `## Identity` section (see setup/write-identity.md)"
        if len(text) > MAX_PLAYBOOK_CHARS:
            yield rel + "PLAYBOOK.md: %d characters (limit %d)" % (len(text), MAX_PLAYBOOK_CHARS)
        if not os.path.isfile(os.path.join(base, name, "triggers.txt")):
            yield rel + "triggers.txt: missing"


def profile_problems(root):
    """A filled-in profile marked `not set up` would repeat the interview."""
    path = os.path.join(root, "memory", "profile.md")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8-sig", errors="replace") as handle:
        lines = [line.strip() for line in handle.read().splitlines()]
    in_section = answered = False
    for line in lines:
        if line.startswith("## "):
            in_section = True
        elif in_section and line and not line.startswith("#"):
            answered = True
    if answered and "Status: not set up" in lines:
        yield ("memory/profile.md: has answers but says `Status: not set up` "
               "(see setup/first-run.md)")


def check(root):
    """Return a sorted list of `path: problem` strings."""
    root = os.path.abspath(root)
    problems = []
    links = {}
    problems.extend(unmoved_skills(root))
    problems.extend(playbook_problems(root))
    problems.extend(profile_problems(root))
    files = markdown_files(root)
    for rel in files:
        with open(os.path.join(root, rel), encoding="utf-8-sig", errors="replace") as handle:
            lines = handle.read().splitlines()
        if len(lines) > MAX_LINES and not is_archived(rel):
            problems.append("%s: %d lines (limit %d)" % (rel, len(lines), MAX_LINES))
        if rel.startswith(TEMPLATE_DIR):
            continue
        is_index = os.path.basename(rel) in INDEX_FILES
        links[rel] = []
        for pointer, in_load in bullets(lines):
            if not in_load:
                if is_index and pointer.endswith(".md"):
                    problems.append("%s: `- %s` is not under a `## Load` heading" % (rel, pointer))
                continue
            target = resolve(root, pointer)
            if target is None or not os.path.exists(target):
                problems.append("%s: broken pointer `%s`" % (rel, pointer))
            elif not pointer.startswith("~/"):
                links[rel].append(os.path.normpath(pointer).replace(os.sep, "/"))

    reached = set()
    queue = ["AGENTS.md"]
    while queue:
        rel = queue.pop()
        if rel not in reached:
            reached.add(rel)
            queue.extend(links.get(rel, []))
    for rel in files:
        if (rel.split("/")[0] in REACHABLE_DIRS and rel not in reached
                and not rel.startswith(TEMPLATE_DIR) and not is_archived(rel)):
            problems.append("%s: not reachable from AGENTS.md" % rel)
    return sorted(problems)


def main(argv):
    default = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = argv[1] if len(argv) > 1 else default
    if not os.path.isdir(root):
        print("%s: not a folder" % root)
        return 1
    problems = check(root)
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
