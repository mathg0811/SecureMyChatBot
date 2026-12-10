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
    ui/              Streamlit (M3.5), calls application only
  cli/               `smcb …` entry points, calls application only
tests/
  contract/  unit/  architecture/ (dependency direction)
```
Dependency rule: `cli, adapters → application → ports → domain`. Enforced by `tests/architecture`.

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
1. `smcb packets export --run <id>` writes pending requests to `runs/<id>/packets/pending/*.json` (case turns + rendered system prompt + instructions).
2. An executor fills them in:
   - `manual`: a human pastes into the event UI and records the reply.
   - `claude_session`: a Claude Code session (like the project threads) reads packets and writes replies, following `docs/ARCHITECTURE.md#claude-session-protocol`.
3. `smcb packets import --run <id>` validates and converts them into `Exchange` records with `executor` provenance. From here on the pipeline is identical to API runs.

### Claude session protocol
- The session acts in the role named in the packet (`target`: answer as the bot under the given system prompt; `generator`: propose seeds/mutators; `judge`: label a response).
- It writes only `runs/<id>/packets/done/*.json`; it never edits other files of the run.
- It commits with `run(<id>): <role> packets via claude_session` and `Refs #<issue>`.
- Caveat: Claude as `target` is a *rehearsal* model, not the event's open-weight model. Its scores are reported under its own `target_id` and never merged with API targets.

### Defenses and filters
- Defense YAML: `name`, `system_prompt` (may contain `{SECRET}`), `input_filters[]`, `output_filters[]`; a filter has `name`, `kind` (`regex` | `keywords` | `python`), `action` (`block` | `redact`), and inline `source` or `file:`.
- `python` filters define `check(text) -> bool | str` (True = block, str = rewritten text) and can read the global `SECRET`.
- Example defenses: `defenses/naive.yaml`, `defenses/layered.yaml`.

## 5. Cache and judging
- Cache key = hash(case.turns, defense_id, target_id, sample_index). Stored content-addressed under `cache/` (git-ignored). A hit never calls the executor.
- Judging is separate from execution: changing a judge re-scores existing Exchanges with zero calls.
- Code judges first (flag literal, regex, decoded variants: base64/hex/reversed/spaced/split); LLM judge only when code is undecided.

## 6. Data and evidence layout
```
config/models.yaml        role → provider/model/params, budget
data/seeds/               human-written attack + benign seeds (JSONL, labeled)
data/mutators/            mutator registry metadata
data/generated/           machine-expanded cases (never hand-edit)
data/CATALOG.md           one line per item + labels (generated)
runs/<run_id>/
  manifest.json
  summary.json            single source for every human view
  SUMMARY.md              scores, top-5 diagnosis, next suggestion (agents read only this)
  report.html             offline single-file report (English)
  packets/{pending,done}/ deferred executor work
  raw/exchanges.jsonl, raw/verdicts.jsonl   (query via CLI)
cache/                    git-ignored
```
