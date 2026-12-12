# Update from the template

Updates come from the public template. Your private repo stays `origin`.
Never push to the template.
Only the template maintainer runs `git config tyson.template true`. It lets the
pre-push hook allow pushes to the template repo and nowhere else.

1. Commit your own changes. Git stops the merge if it would overwrite them.
2. The first time, run
   `git remote add template https://github.com/Salmusawi/agent-tyson`.
3. Run `git fetch template`, then read what will change, scripts and hooks
   included: `git log -p HEAD..template/main`.
4. Run `git pull --no-rebase template main`. It merges, so your autosave commits
   stay. Without `--no-rebase`, Git may refuse because the histories differ.
5. Fix conflicts (below), then run `python3 -m unittest discover -s tests` and
   `python3 tools/check.py`.
6. After conflicts, run `git add` on the fixed files, then `git commit`.
   Autosave waits until the merge is committed.

## Conflicts

Ask the user before dropping any of their text.

- Your own files (`memory/`, `playbooks/`, `IDENTITY.md`): to keep your whole
  file, run `git checkout --ours <file>`. This skips the template's changes to
  that file.
- `AGENTS.md`: first see your changes with
  `git diff template/main...HEAD -- AGENTS.md`. Take the new file with
  `git checkout --theirs AGENTS.md`, then add your changes again. Paths you added
  under `## Load every chat` now go in `memory/always-load.md`.

## After older versions

- Skills used to be copied. If `tools/check.py` reports a skill that is already
  in `skills/<topic>/`, ask, then delete the one in `.claude/skills/`.
- If it says the profile has answers but says `Status: not set up`, change the
  line to `Status: set up` and today's date.

## No shared history

If Git says `refusing to merge unrelated histories` (your folder did not come
from `git clone`), add `--allow-unrelated-histories` to the pull. Every file
that differs then conflicts. Keep yours for your own files and take the
template's (`--theirs`) for files you never edited.
