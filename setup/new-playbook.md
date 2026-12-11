# New playbook

Use this for requests like "add a playbook for fitness".

## Ask

1. What is it for?
2. What words or situations should trigger it?
3. What should it remember?
4. How should it help?
5. Are there files or skills to link?

## Create

1. Pick a short lowercase name. If a similar playbook exists, update that one.
2. Copy `playbooks/_template/` to `playbooks/<name>/`.
3. Replace every `<name>` placeholder in the copied files.
4. Follow `setup/write-identity.md` to write its `## Identity`. Add linked files
   as path bullets under a `Load when` heading.
   Put the words that should load it in `triggers.txt`, one per line. Prefer
   specific words; common ones like "go" would load it by mistake.
5. Add a `Load when` entry for its `PLAYBOOK.md` in `playbooks/INDEX.md`.
6. Create `skills/<name>/` for this topic's skills.
7. Run `python3 tools/check.py` and fix what it reports.
