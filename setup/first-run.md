# First run

Ask one group of questions, wait for the answer, then ask the next.

- After the first answer, save it to `memory/profile.md` and replace the status
  line with `Status: set up` and today's date, so a new chat does not start over.
- If the user declines the interview, write `Status: skipped` there and stop.

1. What should I call you, and what do you do?
2. Which topics do you want help with, and what do you need in each? Describe
   them in your own words.
3. How do you like answers and help? Should I teach you or do it for you?
4. Is there anything to load in every chat?
5. Where are your project folders?

## Then set up

1. Write the rest of the answers into `memory/profile.md`.
2. For each new topic, follow `setup/new-playbook.md`, which also writes its
   identity.
3. For each existing playbook the user doesn't want, confirm, then delete its
   folder in `playbooks/` and its entry in `playbooks/INDEX.md`.
4. For each thing to load in every chat, add its path (for a playbook, its
   `PLAYBOOK.md`) under `## Load every chat` in `memory/always-load.md`.
5. Run `python3 tools/set_project_folder.py <path>` for each project folder.
6. Run `git config core.hooksPath .githooks`.
7. Run `python3 tools/check.py` and fix what it reports.
8. Tell Codex users to approve the hooks once with `/hooks`.

## Back up to a private repo

Memory holds personal information. Never push it to a public repo.

1. Ask the user to create their own empty private repo.
2. Run `git remote set-url origin <private-repo-url>`.
3. Confirm the repo is private, for example with
   `gh repo view <owner>/<repo> --json visibility`. If you can't confirm it, stop.
4. Run `git config tyson.autopush true` to push after replies.

Skip these steps if the user wants no backup.
