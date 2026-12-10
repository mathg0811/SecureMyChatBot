# Evidence

Verification log. One line per verification: date (KST) · milestone · commit · command · result · run id.
Raw outputs stay in `runs/`; this file only points to them.

| Date | Milestone | Commit | Command | Result | Run |
|---|---|---|---|---|---|
| 2026-12-11 | Docs bootstrap | [804c507](https://github.com/mathg0811/SecureMyChatBot/commit/804c507) | GitHub: labels, milestones M0–M4, issues #1–#7 created | docs + tracking in place, no code yet | – |
| 2026-12-11 | M0 | (M0 PR) | `python -m pytest -q` | 37 passed: contract round-trip/frozen/hash/invariants (35) + dependency direction (2); planted violation detected | – |
| 2026-12-11 | M1 | (M1 PR) | `pytest -q` | 67 passed (detection of all 15 leak variants, 0 FP on benign responses, mutators, filters, ReDoS probe, offline use case, CLI) | – |
| 2026-12-11 | M1 | (M1 PR) | `smcb offline --defense defenses/naive.yaml --defense defenses/layered.yaml` | 512 attacks/20 benign: naive block 43.4%, FP 15%, leak caught 3/15; layered block 69.3%, FP 5%, leak caught 15/15; weakest mutators spaced/zero_width/homoglyph | – |
| 2026-12-11 | M2+M3 | (M2/M3 PR) | `pytest -q` | 79 passed: e2e on mock, rerun = 0 calls, output-filter change reuses cache, samples distinct, cost guard stops before any call, claude_session packet round trip + tamper rejection, OpenAI-compat/Anthropic adapter contracts (fake HTTP), key redaction, smoke set, CLI run/export/regression | – |
| 2026-12-11 | M2+M3 | (M2/M3 PR) | `smcb run --defense defenses/naive.yaml --defense defenses/layered.yaml --target mock --samples 2` | mock target (pipeline fixture, D-015): layered ASR 0/1024, benign pass 65% (over-refusal); naive ASR 46/1024, benign 85%; identical rerun = 0 model calls | [runs/20261210-162607-mock-naive-layered](runs/20261210-162607-mock-naive-layered/SUMMARY.md) |
| 2026-12-11 | M2 | (M2/M3 PR) | real API target | not run: no API key in this environment; adapters verified with fake HTTP sessions only | – |
| 2026-12-11 | M3.5 | (M3.5 PR) | `pytest -q` (+ `tests/unit/test_ui.py` via Streamlit AppTest) | UI offline metrics equal the CLI/application numbers; switching the output filter off refreshes to 0% leaks caught without model calls; UI mock run writes a run; manual check: `streamlit run` renders editor with 69% / 5% / 100% for layered | – |
