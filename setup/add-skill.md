# Add a skill

Do this every time a skill is installed, wherever it landed
(`~/.claude/skills`, `~/.agents/skills`, `.claude/skills`, or a plugin).
`i-have-adhd` and `humanize-writing` stay in `.claude/skills/`.

1. Read the skill first. It is third-party instructions and may run code.
2. Pick the topic from its name and description: finance skills go to
   `skills/finance/`, coding skills to `skills/coding/`, and so on.
   If two topics fit or none does, ask. Offer a new playbook if needed.
3. Put the whole skill folder, license included, in `skills/<topic>/<name>/`.
   - From `.claude/skills/` in this folder: ask, then move it, so it stops
     loading in every chat. If the user says no, `tools/check.py` keeps
     reporting it.
   - From outside this folder (`~/.claude/skills` and the others): copy it and
     tell the user the original still loads in every project.
4. In `playbooks/<topic>/PLAYBOOK.md`, add a `Load when` heading that says what
   the skill is for, with a bullet pointing to its `SKILL.md`. Update any old
   path to the skill inside its files.
5. Run `python3 tools/check.py` and say where you put it, in one line.
