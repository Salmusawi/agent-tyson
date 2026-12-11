# Add a skill

Do this every time a skill is installed, wherever it landed
(`~/.claude/skills`, `~/.agents/skills`, `.claude/skills`, or a plugin).

1. Read the skill first. It is third-party instructions and may run code.
2. Pick the topic from its name and description: finance skills go to
   `skills/finance/`, coding skills to `skills/coding/`, and so on.
   If two topics fit or none does, ask. Offer a new playbook if needed.
3. Copy the whole skill folder to `skills/<topic>/<name>/`. Keep the original
   and its license.
4. In `playbooks/<topic>/PLAYBOOK.md`, add a `Load when` heading that says what
   the skill is for, with a bullet pointing to the copied `SKILL.md`.
5. Run `python3 tools/check.py` and say where you put it, in one line.
