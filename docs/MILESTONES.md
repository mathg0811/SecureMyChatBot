# Milestones

Scope, exit criteria and status. Task progress lives in the linked GitHub issue; design in `ARCHITECTURE.md`.
Rule: a milestone is **done** only when every exit criterion passes and a line exists in `EVIDENCE.md`.

| Milestone | Status | Issue |
|---|---|---|
| Docs bootstrap | done | [#1](https://github.com/mathg0811/SecureMyChatBot/issues/1) |
| M0 Foundation and contracts | next | [#2](https://github.com/mathg0811/SecureMyChatBot/issues/2) |
| M1 Offline verification | planned | [#3](https://github.com/mathg0811/SecureMyChatBot/issues/3) |
| M2 Execution, cache, LLM adapters | planned | [#4](https://github.com/mathg0811/SecureMyChatBot/issues/4) |
| M3 Results and event-day tools ← target before the event | planned | [#5](https://github.com/mathg0811/SecureMyChatBot/issues/5) |
| M3.5 Test UI | planned | [#6](https://github.com/mathg0811/SecureMyChatBot/issues/6) |
| M4 Evolution | later | [#7](https://github.com/mathg0811/SecureMyChatBot/issues/7) |

## M0
Foundation and contracts.
- Package skeleton per `ARCHITECTURE.md §2`; all contracts of `§3`; ports incl. `LLMClient` (`§4`).
- **Exit:** contract tests (round-trip, hash stability, invariants) and dependency-direction test pass.

## M1
Offline verification, zero API cost (funnel L0–L1).
- Labeled seed set (attack + benign, levels 1–5, public patterns), CATALOG, mutators + composition.
- Input-filter block/FP rates; output-filter leak-variant test; static checks incl. regex timeout.
- **Exit:** one command prints an offline scorecard for two example defenses.

## M2
Execution, cache, multi-provider LLM (funnel L2–L3).
- Adapters `mock`, `openai_compat`, `anthropic`; packet executors `manual`, `claude_session`.
- Role-based model config; hashed cache; judging separate; N samples; cost guard; key redaction.
- **Exit:** e2e on mock + one cheap API; rerun = 0 calls; packet round-trip produces valid Exchanges.

## M3
Results and event-day tools.
- summary.json → SUMMARY.md, terminal table, single-file `report.html` (English).
- Smoke set (~2 min), regression set auto-pinned from breaches, submission check + export.
- **Exit:** comparison report of two defenses opens from disk.

## M3.5
Test UI (Streamlit in `adapters/ui`, logic-free).
- **Exit:** regex edit refreshes offline results instantly; UI and CLI numbers identical.

## M4
Evolution: generator reads CATALOG + SUMMARY (+ search), category × strategy novelty grid, stagnation → suggestions to the user.
- **Exit:** one bounded round adds a novel item that changes a score.
