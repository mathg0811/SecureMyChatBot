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
