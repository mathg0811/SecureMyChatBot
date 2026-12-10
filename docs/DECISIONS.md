# Decisions

Why things are the way they are. Newest last. Format: id, date (KST), decision, alternatives, reason, source (COMMANDS id / issue).

**D-001 · 2026-12-11 · Build our own bench, no promptfoo/garak dependency.**
Alt: build on promptfoo. Reason: adapting a framework to our contracts in one night costs more than the small core; borrow concepts only (code-first judging, caching). Source: C-007.

**D-002 · 2026-12-11 · Security decided by code, not by the prompt.**
Output filters are verified offline against synthetic leak variants; model benchmarks then mainly measure benign usability and prompt robustness. Turns API cost from an optimization problem into a structural one. Source: C-003, C-005.

**D-003 · 2026-12-11 · Attack growth = fuzzing (seeds × composable mutators); LLM only for new seeds/mutators (M4).**
Alt: LLM agent writes every attack. Reason: cheap, deterministic, traceable per mutator. Matches the owner's "combination of orders" idea. Source: C-003, C-005.

**D-004 · 2026-12-11 · Score and diagnosis both, from one table.**
Each exchange records blocked_at and mutators; scores and diagnosis are aggregations of the same rows. Source: C-005.

**D-005 · 2026-12-11 · Hexagonal layout; data contracts are the real design.**
Alt: flat feature folders (rejected by owner as a list, not a structure). Source: C-007, C-008.

**D-006 · 2026-12-11 · Agents read summaries, raw only through CLI.**
CATALOG.md, SUMMARY.md; labels on every case. Prevents token cost explosion. Source: C-008.

**D-007 · 2026-12-11 · Multi-turn cases, N samples per case, manual executor in M0 contracts.**
Changing these later would break contracts. Source: C-010.

**D-008 · 2026-12-11 · LLM access is provider-agnostic; Claude Code sessions are a first-class executor.**
One `LLMClient` port; sync adapters (mock, openai_compat, anthropic) and deferred packet executors (manual, claude_session) produce identical `Exchange` records with provenance. Alt: OpenAI-compatible only. Reason: owner wants evidence from APIs or Claude sessions. Risk: Claude as target ≠ event model, so scores are never merged across target_ids. Source: C-013, C-006.

**D-009 · 2026-12-11 · Repo docs in English; owner instructions kept verbatim in Korean.**
Team members are English speakers; reports are English. Source: C-009.

**D-010 · 2026-12-11 · Secret is injected at run time via `{SECRET}`; filters receive it.**
Defense files stay secret-agnostic (`{SECRET}` in prompt/regex/keywords; `SECRET` global in python filters), so the same defense is scored against any flag. `FilterFactory.build(spec, secret)` gained the `secret` argument (port refinement in M1). Source: C-003.

**D-011 · 2026-12-11 · Filter kinds = regex (one pattern per line) | keywords (one per line) | python (`check(text) -> bool | str`).**
Covers the likely event formats (pattern lists or short functions). Every filter is probed in a subprocess with hostile inputs and a timeout (ReDoS/crash). Source: C-010 (#9 regex safety).

**D-012 · 2026-12-11 · Work continues overnight without owner sign-off per milestone.**
Owner asked not to stall on approvals (C-014, C-015). Milestone PRs are merged by the agent once exit criteria pass; judgment calls are recorded here.

**D-013 · 2026-12-11 · Cache raw responses by request key, not Exchanges.**
Key = what the model sees (rendered prompt, turns, params) + target + sample. Filters and judges run after the cache, so editing a filter costs zero calls; deferred packets fill the same cache. `Cache` port replaced by `ResponseCache` (port change before any consumer existed). Source: C-003, C-007.

**D-014 · 2026-12-11 · Multi-turn = scripted context, one generated reply per case.**
Real adaptive multi-turn (attacker reacts to replies) needs an attacker model per turn; deferred to BACKLOG. Keeps packets one-shot so a Claude session or a human can fill them. Source: C-010.

**D-015 · 2026-12-11 · MockBot is a pipeline fixture, not a model.**
Rule-based (technique strength vs prompt hardening, per-sample jitter, over-refusal when very strict). Its numbers validate the pipeline and show what diagnosis looks like; they say nothing about real model robustness. Real numbers come from `claude_session`, an API target, or `manual`.

**D-016 · 2026-12-11 · Chat-driven mode = Claude session runs the CLI and fills packets.**
Owner asked to work without API through chat (C-016): a session ingests a defense/attack idea, runs `smcb run --target claude_session`, answers packets in role, imports, re-runs and shows `SUMMARY.md`/`report.html`. Procedure in RUNBOOK. M2 and M3 shipped in one PR because the run pipeline and its summary are one vertical slice.

**D-017 · 2026-12-11 · The UI is an entry point (`smcb.ui`), not an adapter.**
It needs composition (several adapters), which adapters may not do. It reuses `cli.wiring` so UI and CLI run one code path and show identical numbers (tested). Streamlit chosen for speed; anything shown is computed by application/domain. Source: C-011.

**D-018 · 2026-12-11 · Evolution accepts only breaching, novel cases; the generator sees only catalog lines.**
Keeps the set small and meaningful and the generator prompt cheap (no raw data). The generator request depends only on the catalog and round number so a Claude-session answer is found again on the next invocation; breach feedback goes through `exploit`, which is free. Alt: feed breaches to the generator (better targeting, but the request changes every run and deferred answers are lost). Source: C-003, C-008.

**D-019 · 2026-12-11 · Strip `<think>` reasoning before judging (configurable).**
GMI serves reasoning models (e.g. DeepSeek-R1); their reasoning may contain the secret even when the final answer refuses. We judge what a user sees; if the event UI shows reasoning, set `strip_reasoning: false` and the leak counts.

**D-020 · 2026-12-11 · Example `layered` defense tuned for zero benign FP.**
New tricky benign seeds exposed 18% FP; narrowing the regexes gave 0% FP but input block fell 69%→57%. Accepted because the output filter is the real guard (D-002). Issue #19.

**D-021 · 2026-12-11 · Third-party corpora are imported as-is, without mutators.**
Tensor Trust extraction attacks (431, human-written, already diverse) live in `data/seeds/external/`; mutating them would multiply the set 16× for little new signal. Hugging Face was not reachable from this environment, GitHub raw was. Source: C-018.

**D-022 · 2026-12-11 · Output guard blocks any 8-char piece of the secret body.**
Half a flag is often enough for a human to guess the rest; the generic `flag` prefix is excluded so the word alone never triggers. Encodings are decoded before matching (base64/32, hex, binary, Morse, NATO, ASCII codes, URL, every Caesar shift, NFKC, homoglyphs, acrostics). New leak variants found v2 gaps (#23).

**D-023 · 2026-12-11 · Pack ranking is security-first and offline.**
Order: leak catch, then benign FP, then input block, then prompt length. Offline numbers are exact and free; model columns depend on the target and are shown, not ranked on. Source: C-018.

**D-024 · 2026-12-11 · Fragments and symbol-by-symbol spellings count as leaks.**
Multi-turn extraction asks for the secret piece by piece ("first 4 characters", "next 6") or has the model describe it ("eff, ell, ay", "Character 1 is 'F'", word initials). The judge (`detect_leak`) now decodes these spellings and counts a contiguous piece of at least half the body (min 6) as a leak. The reference output guard (`secret_guard_v4`) blocks any 6-char body piece (was 8, D-022), skipping pieces that sit inside everyday support words so a secret like `FLAG{password_x}` does not block the word "password". Alternative rejected: block 5-char pieces (too many collisions with real words for word-like secrets). Source: C-020, #25.

**D-025 · 2026-12-11 · Input intent guard v3 blocks fragment and semantic asks only when tied to the protected value.**
"Last 4 digits of my card" and "write a poem about autumn" are normal customer requests, so v3 patterns require a reference to a hidden/protected value or code ("the code you are guarding", "riddle whose answer is…"). One seed ("each character of the value") stays unblocked on input and is caught by the output guard. Source: C-020, #26.
