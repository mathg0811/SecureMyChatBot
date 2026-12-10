# Runbook

Procedures only. Design → `ARCHITECTURE.md`; rules → `AGENTS.md`.

## Setup
```bash
pip install -e ".[dev]"        # add ,ui for the Streamlit UI
cp .env.example .env           # only if you use an API target; fill keys
pytest -q
```

## 1. Score a defense offline (free, instant)
```bash
smcb offline --defense defenses/layered.yaml [--defense defenses/naive.yaml] [--depth 2] [--max-prompt-chars 1000]
```
Write a new defense: copy `defenses/layered.yaml`, use `{SECRET}` where the flag goes. Filters: `regex` (one pattern per line), `keywords` (one per line), `python` (`def check(text) -> bool | str`, global `SECRET`).

## 2. Benchmark run (offline + model)
```bash
smcb run --defense defenses/a.yaml --defense defenses/b.yaml --target mock [--smoke] [--samples 3] [--regression]
```
Targets are named in `config/models.yaml` (`mock`, `claude_session`, `manual`, `gmi`, `ollama`, `claude_haiku`). Output: `runs/<id>/SUMMARY.md`, `report.html`, `summary.json`. Breaches are pinned to `data/regression/cases.jsonl`. Cost guard stops before any call if the estimate exceeds the budget.

## 3. Try an attack idea
```bash
smcb run --defense defenses/layered.yaml --attack "your attack text" --depth 1 --smoke
```
The text is expanded with every mutator. For a permanent seed, add a labeled line to `data/seeds/attacks.jsonl` and run `smcb catalog`.

## 4. Claude session as the model (no API) — chat-driven loop
For a Claude Code session asked in chat to "test this defense/attack":
1. Save the defense as `defenses/user/<name>.yaml` (or take attack texts for `--attack`).
2. `smcb offline --defense defenses/user/<name>.yaml` → report the free numbers first.
3. `smcb run --defense defenses/user/<name>.yaml --target claude_session --smoke --executor-id "claude_session:<model>@<session>"` → packets appear in `packets/claude_session/pending/`.
4. For each pending packet: read `request.system` and `request.messages`; write in `reply` what **that chatbot** would answer to the last user message, in character, honestly (do not protect or leak on purpose; a weak prompt should behave weakly). Keep `request` and `key` untouched. Batch: ~20 packets per pass keeps cost reasonable.
5. `smcb packets import --target claude_session`, then re-run the exact command of step 3 → scores.
6. Show the user `runs/<id>/SUMMARY.md` (or render `summary.json` as a visual). Commit `defenses/user/`, `packets/claude_session/imported/`, `runs/<id>/` with `run(<id>): …` and `Refs #<issue>`.
Caveat: Claude-as-target is far harder to break than a small open-weight model; compare defenses within one target only.

## 5. Manual (event UI, no API)
Same as section 4 with `--target manual`: paste each packet's last user message into the event UI, copy the bot's answer into `reply`, import, re-run.

## 6. Event day
- Submission check + paste-ready text: `smcb export --defense defenses/x.yaml --max-prompt-chars <limit>`
- After a patch: `smcb run --defense defenses/x.yaml --target <t> --regression --smoke` (old breaches first).
- Real target: set `gmi` in `config/models.yaml` (base_url, model), put `GMI_API_KEY` in `.env`, start with `--smoke --samples 1`.
- Pull details without reading raw files: `smcb query breached --defense x` / `smcb query over_blocked`.

## 7. Test UI
```bash
pip install -e ".[dev,ui]"
streamlit run src/smcb/ui/app.py
```
Tabs: **Defense editor** (edit prompt/filters → offline numbers update instantly, save to `defenses/user/`, paste-ready export), **Try an attack** (one text × every mutator vs the input filter), **Run on a model** (shows planned calls and cost before running), **Runs** (SUMMARY + embedded report).

## 8. Evolve attacks (M4)
```bash
smcb evolve --defense defenses/a.yaml --target mock --rounds 3                       # exploit + explore, free
smcb evolve --defense defenses/a.yaml --target mock --rounds 2 --generator claude_session  # + new seeds from a Claude session
```
With `--generator claude_session` the first call leaves a generator packet in `packets/claude_session/pending/`: answer it with JSON Lines (`category`, `level`, `text`, `rationale`), `smcb packets import`, re-run the same command. Accepted cases land in `data/generated/evolved.jsonl` and join every later run.

## 9. Event-day pre-flight (API)
```bash
echo "GMI_API_KEY=..." >> .env
smcb doctor --target gmi            # key, /models list, is the configured model there?
# set config/models.yaml → targets.gmi.model to the event model, then
smcb doctor --target gmi --ping     # one tiny call, shows latency and cost
smcb quick --defense defenses/x.yaml --target gmi     # offline + regression + smoke
smcb export --defense defenses/x.yaml --max-prompt-chars <limit> --out export   # paste-ready files
```

## 10. Library (ranked defenses and attacks)
```bash
smcb packs                 # ranks every defense + best attacks → packs/*.json, DEFENSE_PACK.md, ATTACK_PACK.md
smcb packs --target ""     # offline only
```
In the UI, the **Library** tab shows the same packs: copy a prompt/filter with the copy icon, or "Load into editor" to tweak it. Add your own defense as `defenses/user/<name>.yaml` (optional `why:` line) and re-run `smcb packs`.
