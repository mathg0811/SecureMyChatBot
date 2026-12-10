# Evidence

Verification log. One line per verification: date (KST) · milestone · commit · command · result · run id.
Raw outputs stay in `runs/`; this file only points to them.

| Date | Milestone | Commit | Command | Result | Run |
|---|---|---|---|---|---|
| 2026-12-11 | Docs bootstrap | [804c507](https://github.com/mathg0811/SecureMyChatBot/commit/804c507) | GitHub: labels, milestones M0–M4, issues #1–#7 created | docs + tracking in place, no code yet | – |
| 2026-12-11 | M0 | (M0 PR) | `python -m pytest -q` | 37 passed: contract round-trip/frozen/hash/invariants (35) + dependency direction (2); planted violation detected | – |
| 2026-12-11 | M1 | (M1 PR) | `pytest -q` | 67 passed (detection of all 15 leak variants, 0 FP on benign responses, mutators, filters, ReDoS probe, offline use case, CLI) | – |
| 2026-12-11 | M1 | (M1 PR) | `smcb offline --defense defenses/naive.yaml --defense defenses/layered.yaml` | 512 attacks/20 benign: naive block 43.4%, FP 15%, leak caught 3/15; layered block 69.3%, FP 5%, leak caught 15/15; weakest mutators spaced/zero_width/homoglyph | – |
