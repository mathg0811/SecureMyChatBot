# AGENTS.md — Work guideline

Every human or AI working in this repo follows this file. Read it first, keep it current.
If a rule here conflicts with a later owner instruction in `docs/COMMANDS.md`, the owner wins: update this file in the same commit.

## 1. Purpose of the repo
A test + benchmark bench for LLM chatbot defenses (system prompt, input filter, output filter) and attacks.
Cheap checks first (static, offline filter tests), expensive model calls last, every call cached, every run kept as evidence.
Design: `docs/ARCHITECTURE.md`. Plan: `docs/MILESTONES.md`.

## 2. How work proceeds
1. **Milestone by milestone.** Work only on the current milestone (`docs/MILESTONES.md`). Do not start the next one until the exit criteria pass and the evidence is recorded.
2. **Contracts and tests first.** For any new module: define/extend the contract (domain model or port) → write contract tests → implement → verify.
3. **Every owner instruction is logged verbatim** in `docs/COMMANDS.md` before acting on it.
4. **Push back.** The owner is an expert in AI and SW architecture but new to security. Propose better designs; do not just transcribe the owner's design. Record significant choices in `docs/DECISIONS.md`.
5. **Stop at milestone boundaries** and report: what was built, evidence, weaknesses found, proposed next step.

## 3. Code rules
- **Hexagonal layers**, one dependency direction: `cli/adapters → application → ports → domain`. `domain` imports nothing from outer layers or third-party I/O libraries. Enforced by a test.
- **Single responsibility** per module; one reason to change.
- **Minimal-change interfaces.** Swapping a provider, store, judge or UI touches one adapter file only. If a change ripples through layers, stop and fix the boundary first.
- **Contracts are immutable** (frozen dataclasses), carry `schema_version`, and are tested for round-trip and hash stability. Breaking a contract = bump version + DECISIONS entry.
- No spaghetti: no cross-adapter imports, no business logic in `cli/` or `adapters/ui/`, no global mutable state.
- Secrets only in `.env` (never committed); redact keys in any persisted output.

## 4. Data and evidence rules
- Agents read summaries, not raw data: `data/CATALOG.md`, `runs/<id>/SUMMARY.md`. Raw files (`runs/<id>/raw/`, `cache/`) are accessed through CLI queries only.
- Every case carries labels: `kind, level, category, mutators, origin, source`.
- `data/generated/` and `runs/` are machine-written. Never hand-edit; runs are append-only.
- Results from different executors (`api`, `mock`, `manual`, `claude_session`) are never merged into one score; reports group by `target_id`.

## 5. Document responsibilities (one fact, one place)
Other files **link** to the owner of a fact; they never copy it.

| File | Owns | Does NOT contain |
|---|---|---|
| `AGENTS.md` | How to work: process, code/doc/git rules | Plans, designs, results |
| `README.md` | What this is, quickstart, links | Rules, plans |
| `docs/ARCHITECTURE.md` | Current design: layers, contracts, data layout, executors | Why (→ DECISIONS), when (→ MILESTONES) |
| `docs/DECISIONS.md` | Why: dated decision records with alternatives | Current design detail |
| `docs/MILESTONES.md` | What and when: scope, exit criteria, status, issue link per milestone | Task-level progress (→ GitHub issues) |
| `docs/BACKLOG.md` | Unscheduled ideas | Anything already in a milestone |
| `docs/PLAYBOOK.md` | Attack patterns and defense recipes to reference, with how to try each | Procedures, results |
| `docs/RUNBOOK.md` | Step-by-step procedures (commands) for humans and Claude sessions | Design, rules |
| `docs/EVIDENCE.md` | Verification log: date, milestone, commit, command, one-line result, run id | Raw outputs (→ `runs/`), narrative |
| `docs/COMMANDS.md` | Owner instructions, verbatim, dated, numbered | Interpretation (→ DECISIONS / issues) |
| `data/CATALOG.md` | One line per seed/mutator with labels (generated) | Full texts |
| `runs/<id>/SUMMARY.md` | One run's scores, diagnosis, next suggestion | Cross-run conclusions (→ EVIDENCE) |
| GitHub issues | Task progress, problems, improvements | Plans (link to MILESTONES) |

## 6. Git and GitHub traceability
- Each milestone has a **GitHub milestone + tracking issue**. Sub-tasks, problems and improvements get their own issues with labels `type:feature | type:problem | type:improvement | type:decision | type:docs`.
- **Commits**: Conventional style `type(scope): summary` + body explaining *why* + `Refs #N` / `Closes #N`. One logical change per commit. Tests and code for a change go in the same commit.
- **Problems found during verify** → open a `type:problem` issue before fixing, close it from the fixing commit. This is how the history of problems and fixes stays visible on GitHub.
- Milestone completion: tick the tracking issue checklist, add the EVIDENCE line, close the issue from the commit.
- **One PR per milestone** (or per independent fix) into `main`, body = what changed, exit-criteria evidence, `Closes #N`. The agent merges its own PR once exit criteria pass (owner instruction C-014), then ticks the milestone checklist and closes the issues.
- Never commit `.env`, `cache/`, or credentials.

## 7. Keeping this file alive
Update this file in the same commit whenever the owner changes how work should be done, and add a `type:docs` note to the commit body. Do not let it drift from practice.
