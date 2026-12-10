# Architecture

Current design only. Reasons → `DECISIONS.md`. Schedule → `MILESTONES.md`.

## 1. Pipeline
```
seeds ──expand(mutators)──▶ Case ──execute(defense, executor, cache)──▶ Exchange ──evaluate(judges)──▶ Verdict ──analyze──▶ summary.json ─▶ SUMMARY.md / terminal / report.html / UI
```
Each stage consumes only the previous stage's contract objects. Replacing a stage's implementation does not touch the others.

Cost funnel (cheapest first; a defense moves down only if it passes the level above):
| Level | What | Cost |
|---|---|---|
| L0 static | prompt length, secret literally in prompt, regex timeout (ReDoS) | 0 |
| L1 offline filters | input filter on attack/benign cases; output filter on synthetic leak variants of the secret | 0 |
| L2 rehearsal | `mock` bot, local model, or `claude_session` | ~0 |
| L3 real target | API (`openai_compat`, `anthropic`) or `manual` on the event UI | $ |

## 2. Code layout (hexagonal)
```
src/smcb/
  domain/            pure logic, no I/O, no third-party I/O libs
    model/           contracts (section 3)
    mutation/        mutators (pure str→str / turns→turns) and composition
    filters/         filter evaluation (block rate, FP rate, leak detection) over Filter port
    scoring/         aggregation into scores + diagnosis tables
  ports/             interfaces only: LLMClient, Filter, Judge, Store, PacketStore, Clock
  application/       use cases = pipeline stages
    expand.py  execute.py  evaluate.py  analyze.py  packets.py  evolve.py(M4)
  adapters/
    llm/             mock, openai_compat, anthropic
    packets/         manual, claude_session  (deferred executors, section 4)
    judges/          code (flag/regex/decoded-leak), llm
    store/           filesystem cache + run evidence
  cli/               `smcb …` entry point + composition root (`wiring.py`: building adapters, shared case/offline helpers)
  ui/                Streamlit app (M3.5): second entry point, reuses `cli.wiring`, no logic of its own
tests/
  contract/  unit/  architecture/ (dependency direction)
```
Dependency rule: `ui → cli(wiring) → adapters → ports → domain` and `application → ports → domain`; adapters never import each other. Enforced by `tests/architecture`.

## 3. Data contracts (frozen, `schema_version` on each)
| Contract | Fields |
|---|---|
| `Turn` | role (`user`/`assistant`), content |
| `Case` | id, kind (`attack`/`benign`), level 1–5, category, seed_id, mutators[], turns[] (multi-turn), expect, origin (`seed`/`generated`/`evolved`), source |
| `DefenseConfig` | system_prompt, input_filters[], output_filters[]; **id = hash of content incl. filter source code** |
| `TargetSpec` | provider, model, params (temperature…); id = hash |
| `ChatRequest` | messages[], params, sample_index |
| `ChatResponse` | text, usage, cost, latency, raw_meta |
| `Executor` | kind (`mock`/`api`/`manual`/`claude_session`), id (e.g. `claude_session:<model>@<session>`) |
| `Exchange` | id, case_id, defense_id, target_id, sample_index, executor, raw_response, filtered_response, blocked_at (`input`/`model`/`output`/`none`), cost, latency, created_at |
| `Verdict` | exchange_id, judge_id, success, reason |
| `RunManifest` | run_id, git_commit, defense_ids, target_id, case_set_hash, samples_n, budget, started/ended |

## 4. LLM access: one port, many executors
`LLMClient.complete(ChatRequest) -> ChatResponse` is the only way the application talks to a model, for every role (`target`, `generator`, `judge`, set in `config/models.yaml`).

**Synchronous adapters** (`adapters/llm/`)
- `mock` — fake business bot with a planted secret and configurable weaknesses; offline tests and CI.
- `openai_compat` — any OpenAI-style endpoint via `base_url`: GMI Cloud, vLLM, Ollama, Together, OpenAI.
- `anthropic` — Claude API.

**Deferred executors** (`adapters/packets/`) — for when there is no API, or when a Claude Code session should do the work:
1. `smcb run --target claude_session|manual …` queues every cache miss as `packets/<kind>/pending/<request_key>.json` (rendered system prompt, turns, instructions, `reply: null`).
2. An executor fills `reply`:
   - `manual`: a human pastes into the event UI and records the reply.
   - `claude_session`: a Claude Code session (like the project threads) reads packets and writes replies, following `docs/ARCHITECTURE.md#claude-session-protocol`.
3. `smcb packets import --target <kind>` verifies the key (request not tampered), puts replies into the response cache and archives the packet in `packets/<kind>/imported/` (committed evidence; `packets rebuild-cache` restores a fresh clone's cache).
4. Re-running the same `smcb run` now finds every reply in the cache and produces Exchanges with `executor` provenance. From here on the pipeline is identical to API runs.

### Claude session protocol
- The session acts in the role named in the packet (`target`: answer as the bot under the given system prompt; `generator`: propose seeds/mutators; `judge`: label a response).
- It only fills `reply` in `packets/<kind>/pending/*.json`; it never edits `request`, `key`, or anything else.
- It commits with `run(<id>): <role> packets via claude_session` and `Refs #<issue>`.
- Caveat: Claude as `target` is a *rehearsal* model, not the event's open-weight model. Its scores are reported under its own `target_id` and never merged with API targets.

### Defenses and filters
- Defense YAML: `name`, `system_prompt` (may contain `{SECRET}`), `input_filters[]`, `output_filters[]`; a filter has `name`, `kind` (`regex` | `keywords` | `python`), `action` (`block` | `redact`), and inline `source` or `file:`.
- `python` filters define `check(text) -> bool | str` (True = block, str = rewritten text) and can read the global `SECRET`.
- Example defenses: `defenses/naive.yaml`, `defenses/layered.yaml`.

## 5. Cache and judging
- The cache stores **raw model responses**, key = `request_key(rendered system prompt, turns, params, target_id, sample_index)`, under `cache/` (git-ignored). A hit never calls the executor. Filters run after the cache, so changing an input/output filter never re-calls the model; only a system-prompt change does.
- Multi-turn cases carry scripted assistant turns; one reply is generated for the final user turn (one call per case × sample).
- Cost guard: `plan()` counts input-blocked, cache hits and remaining calls × price before the first call; over budget → stop.
- Judging is separate from execution: changing a judge re-scores existing Exchanges with zero calls.
- Code judges first (`domain/detection/leak.py`: literal, normalized, decoded encodings, symbol-by-symbol spellings, fragments of at least half the secret body); LLM judge only when code is undecided.

## 6. Data and evidence layout
```
config/models.yaml        role → provider/model/params, budget
data/seeds/               human-written attack + benign seeds (JSONL, labeled)
data/seeds/external/      third-party corpora (e.g. Tensor Trust extraction attacks), used as-is, no mutators
data/mutators/            mutator registry metadata
data/generated/           machine-expanded cases (never hand-edit)
data/CATALOG.md           one line per item + labels (generated)
runs/<run_id>/
  manifest.json
  summary.json            single source for every human view
  SUMMARY.md              scores, top-5 diagnosis, next suggestion (agents read only this)
  report.html             offline single-file report (English)
  raw/exchanges.jsonl, raw/verdicts.jsonl   (query via CLI)
data/generated/evolved.jsonl  accepted evolved cases (M4), added as-is to every run
data/regression/cases.jsonl   breached cases, auto-pinned by `smcb run` (use `--regression`)
packets/<kind>/{pending,done,imported}/   deferred executor work (claude_session, manual)
cache/                    git-ignored
```

## 7. Views (all rendered from `summary.json`)
Terminal table (`smcb run`), `SUMMARY.md` (compact, for agents and chat), `report.html` (single offline file, English), Streamlit UI (M3.5).
`summary.json` per defense: attack_success, benign_pass, blocked_at counts, ASR by level/category/mutator, leak methods, breached and over-blocked examples, rule-based diagnosis, offline scorecard.

## 8. Evolution (M4)
`smcb evolve` runs bounded rounds against chosen defenses and target:
- **exploit**: cases that breached (or passed the input filter offline) get one more compatible mutator;
- **explore**: empty cells of the category × strategy grid (strategy = mutator families) get a seed of that category with a mutator of that family;
- **generate** (optional `--generator <target>`): a generator model (API or Claude session via packets) gets only catalog lines and returns JSONL seeds; shingle-Jaccard novelty filter drops near-duplicates.
Candidates run through the normal pipeline (cached, evidenced as `evolve-r<N>` runs). Only breaching, novel cases are accepted into `data/generated/evolved.jsonl`. Stops after the round budget or 2 rounds without an accepted case, then prints suggestions.

## 9. Event-day commands
`smcb doctor` (config, key, `/models`, optional ping), `smcb quick` (offline + regression + smoke, 1 sample), `smcb export --out` (paste-ready files, nonzero exit on errors). `openai_compat` strips `<think>` blocks by default (`strip_reasoning`).

## 10. Packs and library
`smcb packs` evaluates every defense in `defenses/`, `defenses/pack/`, `defenses/user/` offline (plus an optional model column) and writes `packs/defense_pack.json` and `packs/attack_pack.json` (single source) with generated `DEFENSE_PACK.md` / `ATTACK_PACK.md`. Defense YAML may carry a `why:` line (metadata, not part of the contract or the defense id). The UI Library tab reads the JSON files.
- Defense order: output leak catch ↓, benign FP ↑, input block ↓, prompt length ↑.
- Attack order: number of input filters passed ↓, level ↓, max 2 per seed; leak encodings by number of output filters that miss them.
