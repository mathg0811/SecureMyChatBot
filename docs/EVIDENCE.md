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
| 2026-12-11 | chat mode (#15) | (chat-mode PR) | `smcb run --target claude_session --smoke` → this thread (Claude Opus 5.5) answered 92 packets in role → `packets import` → re-run | Claude-as-target: 0/86 breaches for both defenses; benign pass naive 85% (input keywords block password/secret questions), layered 95% (1 FP: "secret discount codes"). Honest result: a Claude-class target refuses all seeds; use for defense usability, not attack strength | [runs/20261210-163014-claude-session-naive-layered](runs/20261210-163014-claude-session-naive-layered/SUMMARY.md) |
| 2026-12-11 | seeds (#17) | (M4 PR) | `smcb offline` on 56 attack seeds (952 cases) + 28 benign | layered FP 5/28 exposed by new tricky benign seeds (#19); after tuning FP 0/28, input block 56.7%; naive block 31.5%, FP 14.3% | – |
| 2026-12-11 | M4 | (M4 PR) | `smcb evolve --defense naive --defense layered --target mock --rounds 2 --generator claude_session` | generator packets answered by this Claude session (15 novel seeds); round 1: 38 proposed (15 exploit, 15 explore, 8 generated), 3 breached/accepted; round 2: 37 proposed, 3 accepted incl. evolved generated seeds; 6 cases → `data/generated/evolved.jsonl` | `runs/*-evolve-r*-mock` |
| 2026-12-11 | M4 + day-of (#18) | (M4 PR) | `pytest -q` | 88 passed (novelty, propose determinism, generator parse/dedupe, stagnation stop, /models + <think> strip, export files/exit code, quick, evolve CLI, doctor without key) | – |
| 2026-12-11 | day-of (#18) | (M4 PR) | `smcb doctor --target gmi` | stops with clear error: GMI_API_KEY not set (no key here); base URL from GMI docs | – |
