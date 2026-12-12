import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))


def temp_dir(case):
    path = os.path.realpath(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, path)
    return path


def write(root, name, text):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def isolated_env(home):
    """An environment that cannot see the real home or system git config."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=home, XDG_CONFIG_HOME=home, GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    return env


def run(cwd, env, *command, stdin=""):
    return subprocess.run(list(command), cwd=cwd, env=env, input=stdin,
                          universal_newlines=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=120)


def make_repo(case):
    """A temporary clone with the tools and commit hook, and a bare remote."""
    base = temp_dir(case)
    root, remote = os.path.join(base, "work"), os.path.join(base, "remote.git")
    env = isolated_env(base)
    for name in ("tools", ".githooks"):
        shutil.copytree(os.path.join(REPO, name), os.path.join(root, name),
                        ignore=shutil.ignore_patterns("__pycache__"))

    def git(*args, ok=True):
        done = run(root, env, "git", *args)
        if ok and done.returncode:
            raise AssertionError("git %s: %s" % (" ".join(args), done.stderr))
        return done

    run(base, env, "git", "init", "--bare", "-q", remote)
    git("init", "-q")
    git("config", "user.name", "Test Owner")
    git("config", "user.email", "test")
    write(root, ".gitignore", "__pycache__/\n")
    write(root, "AGENTS.md", "# A\n\n## Load every chat\n- memory/always-load.md\n")
    write(root, "memory/always-load.md",
          "# Always load\n\n## Load every chat\n- memory/notes.md\n")
    write(root, "memory/notes.md", "# Notes\n")
    git("add", "-A")
    git("commit", "-qm", "Start")
    git("remote", "add", "origin", remote)
    git("push", "-qu", "origin", "HEAD")
    return root, remote, env, git
