# agent-tyson
A template folder for a general assistant that you open in Claude Code or Codex.
It keeps its instructions in short Markdown files called playbooks, one per topic. It reads only the ones your request needs. There is no database.

## Start
You need Git, Python 3, and Claude Code or Codex.

```sh
git clone https://github.com/Salmusawi/agent-tyson
cd agent-tyson
git config core.hooksPath .githooks
claude   # or: codex
```

In your first chat, the assistant interviews you and saves your profile.  
Codex users: run `/hooks` and approve the project hooks.  
`CLAUDE.md` is a symlink, so you need symlink support (Windows is untested). Inside Codex, setup steps that write to `.git` or `.codex` may ask for approval.

## Folder layout
- `AGENTS.md`, `CLAUDE.md`: the entry instructions
- `setup/`: the first-chat interview
- `playbooks/`: one folder per topic
- `skills/`: your added skills, one folder per topic, such as `skills/finance/`
- `memory/`: what the assistant saves about you and your work
- `tools/`, `tests/`: helper scripts and their tests
- `.claude/`, `.codex/`, `.agents/`, `.githooks/`: skills, settings and hooks

## Add a playbook
Say what you want, such as "add a budgeting playbook for my monthly salary".
The agent researches its identity (system prompt) and puts it in `PLAYBOOK.md`. A hook adds it when your message has a word from `triggers.txt`, or starts with the playbook's name and a colon, such as `finance:`.
Files find each other through pointers. A pointer is a path on its own bullet under a heading that starts with `## Load`, such as "load when" a topic comes up.
Playbooks under `## Load every chat` in `memory/always-load.md` are always read.

## Saving
The assistant is told to save on its own, and hooks back this up. Both are likely to work, but neither is guaranteed. Check that anything important was saved.

## Private backup
Your memory files are personal. **Never push them to a public repository.** A pre-push hook blocks personal files from public repos. It needs network access to GitHub to check privacy.
Make your own **private** repository (not a fork of this one), then run:

```sh
git remote set-url origin <your-private-repo-url>
git push -u origin HEAD
git config tyson.autopush true   # optional: push after replies
```

## Get template updates
```sh
git remote add template https://github.com/Salmusawi/agent-tyson   # first time only
git pull --no-rebase template main   # commit your work first
python3 -m unittest discover -s tests && python3 tools/check.py
```
Fix any merge conflicts before the last line. `setup/update.md` says how to keep your own files.

## Credits and license
- Idea: [almahdi/agent-ember](https://github.com/almahdi/agent-ember)
- `i-have-adhd` skill: [ayghri/i-have-adhd](https://github.com/ayghri/i-have-adhd), also adapted in [almahdi/skills](https://github.com/almahdi/skills)
- `humanize-writing` skill: from Wikipedia's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)

This project uses the MIT License (`LICENSE`), except third-party skills in `.claude/skills/` and `skills/`. Each of those has its own license, in its folder.
