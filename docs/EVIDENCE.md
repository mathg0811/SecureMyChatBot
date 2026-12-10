# Evidence

Verification log. One line per verification: date (KST) · milestone · commit · command · result · run id.
Raw outputs stay in `runs/`; this file only points to them.

| Date | Milestone | Commit | Command | Result | Run |
|---|---|---|---|---|---|
| 2026-12-11 | Docs bootstrap | [804c507](https://github.com/mathg0811/SecureMyChatBot/commit/804c507) | GitHub: labels, milestones M0–M4, issues #1–#7 created | docs + tracking in place, no code yet | – |
| 2026-12-11 | M0 | (M0 PR) | `python -m pytest -q` | 37 passed: contract round-trip/frozen/hash/invariants (35) + dependency direction (2); planted violation detected | – |
