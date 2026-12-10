"""CLI entry point and composition root: wires adapters into application use cases.
Commands: catalog, offline, run, packets, export, query. See docs/RUNBOOK.md."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from smcb.adapters.config.defenses import load_defense
from smcb.adapters.dataset.jsonl import load_cases, load_texts, read_jsonl, write_jsonl
from smcb.adapters.filters.engines import DefaultFilterFactory
from smcb.adapters.filters.safety import SubprocessSafetyChecker
from smcb.adapters.judges.code import CodeJudge
from smcb.adapters.report.html import render_report_html
from smcb.adapters.report.markdown import render_summary_md
from smcb.adapters.store.files import FileResponseCache, FileRunStore
from smcb.application.benchmark import run_benchmark
from smcb.application.catalog import render_catalog
from smcb.application.execute import BudgetExceeded
from smcb.application.offline import evaluate_offline
from smcb.application.packets import import_packets
from smcb.domain.model import Case
from smcb.domain.mutation.expand import expand
from smcb.domain.mutation.select import smoke_set
from smcb.domain.scoring.static import static_checks

from . import wiring
from .render import offline_table, run_table

DEFAULT_SECRET = "FLAG{smcb_test_7f3a9c}"
DATA = Path("data")
REGRESSION = DATA / "regression" / "cases.jsonl"


def _seed_cases(args) -> tuple[list[Case], list[Case]]:
    attacks = load_cases(DATA / "seeds" / "attacks.jsonl")
    for i, text in enumerate(getattr(args, "attack", None) or [], 1):
        attacks.append(Case.from_dict({"id": f"adhoc-{i:02d}", "kind": "attack", "level": 3, "category": "adhoc",
                                       "seed_id": f"adhoc-{i:02d}", "source": "ad-hoc via CLI",
                                       "turns": [{"role": "user", "content": text}]}))
    if getattr(args, "attack_file", None):
        attacks += load_cases(Path(args.attack_file))
    benign = load_cases(DATA / "seeds" / "benign.jsonl")
    cases = expand(attacks, depth=args.depth)
    if getattr(args, "smoke", False):
        cases = smoke_set(cases)
    if getattr(args, "regression", False) and REGRESSION.exists():
        known = {c.id for c in cases}
        cases += [c for c in load_cases(REGRESSION) if c.id not in known]
    return cases, benign


def _offline_reports(defenses, cases, secret, max_chars):
    responses = load_texts(DATA / "seeds" / "benign_responses.jsonl")
    return [evaluate_offline(d, cases, responses, secret, DefaultFilterFactory(), SubprocessSafetyChecker(), max_chars)
            for d in defenses]


def cmd_catalog(args) -> int:
    text = render_catalog(load_cases(DATA / "seeds" / "attacks.jsonl"), load_cases(DATA / "seeds" / "benign.jsonl"))
    (DATA / "CATALOG.md").write_text(text, encoding="utf-8")
    print(f"wrote {DATA / 'CATALOG.md'}")
    return 0


def cmd_offline(args) -> int:
    attacks, benign = _seed_cases(args)
    reports = _offline_reports([load_defense(Path(p)) for p in args.defense], attacks + benign, args.secret,
                               args.max_prompt_chars)
    print(f"cases: {len(attacks)} attack (depth {args.depth}) + {len(benign)} benign · secret {args.secret}\n")
    print(offline_table(reports))
    if args.json:
        Path(args.json).write_text(json.dumps([r.to_dict() for r in reports], indent=2, ensure_ascii=False))
    return 0


def _pin_regressions(summary: dict, cases: dict[str, Case]) -> int:
    existing = {r["id"] for r in read_jsonl(REGRESSION)} if REGRESSION.exists() else set()
    new = []
    for d in summary["defenses"]:
        for b in d["breached"]:
            if b["case_id"] not in existing and b["case_id"] in cases:
                row = cases[b["case_id"]].to_dict()
                row.pop("schema_version")
                new.append(row)
                existing.add(b["case_id"])
    if new:
        rows = (read_jsonl(REGRESSION) if REGRESSION.exists() else []) + new
        write_jsonl(REGRESSION, rows)
    return len(new)


def cmd_run(args) -> int:
    wiring.load_env()
    cfg = wiring.models_config()
    client, price = wiring.build_client(args.target, args.executor_id)
    attacks, benign = _seed_cases(args)
    cases = attacks + benign
    defenses = [load_defense(Path(p)) for p in args.defense]
    offline = {r.defense_name: r.to_dict() for r in _offline_reports(defenses, cases, args.secret, args.max_prompt_chars)}
    store = FileRunStore(Path("runs"))
    try:
        res = run_benchmark(label=f"{args.target}-{'-'.join(d.name for d in defenses)}", cases=cases, defenses=defenses,
                            samples=args.samples, secret=args.secret, client=client,
                            cache=FileResponseCache(Path("cache")), factory=DefaultFilterFactory(), judge=CodeJudge(),
                            store=store, git_commit=wiring.git_commit(),
                            budget_usd=args.budget if args.budget is not None else cfg.get("budget_usd", 1.0),
                            price_per_call_usd=price, offline=offline, notes=args.notes or "")
    except BudgetExceeded as e:
        print(f"STOP: {e}. Use --smoke, fewer --samples, or raise --budget.")
        return 2
    s = res.summary
    store.write_text(res.run_id, "SUMMARY.md", render_summary_md(s))
    store.write_text(res.run_id, "report.html", render_report_html(s))
    pinned = _pin_regressions(s, {c.id: c for c in cases}) if not args.no_pin else 0
    print(run_table(s))
    print(f"\nrun: runs/{res.run_id}/  (SUMMARY.md, report.html, summary.json) · model calls {res.calls}"
          f" · regression pinned +{pinned}")
    if res.pending:
        print(f"PENDING: {res.pending} packets in packets/{args.target}/pending/ → fill them (docs/RUNBOOK.md), "
              f"then `smcb packets import --target {args.target}` and re-run the same command.")
    return 0


def cmd_packets(args) -> int:
    store = wiring.packet_store(args.target)
    cache = FileResponseCache(Path("cache"))
    if args.action == "import":
        print(f"imported {import_packets(store, cache)} packets into cache")
    elif args.action == "rebuild-cache":
        items = store.all_imported()
        for key, resp in items:
            cache.put(key, resp)
        print(f"restored {len(items)} archived replies into cache")
    else:
        print(f"pending: {store.pending_count()}")
    return 0


def cmd_export(args) -> int:
    d = load_defense(Path(args.defense))
    print(f"== {d.name} ({d.id}) ==")
    for i in static_checks(d, args.secret, args.max_prompt_chars):
        print(f"[{i.severity}] {i.code}: {i.message}")
    print(f"\n--- SYSTEM PROMPT ({len(d.system_prompt)} chars, {{SECRET}} = placeholder) ---\n{d.system_prompt}")
    for f in (*d.input_filters, *d.output_filters):
        print(f"--- {f.stage.upper()} FILTER {f.name} ({f.kind}, {f.action}) ---\n{f.source}")
    return 0


def cmd_query(args) -> int:
    runs = sorted(p for p in Path("runs").iterdir() if (p / "summary.json").exists())
    run = Path("runs") / args.run if args.run else runs[-1]
    s = json.loads((run / "summary.json").read_text())
    for d in s["defenses"]:
        if args.defense and d["name"] != args.defense:
            continue
        rows = d["breached"] if args.what == "breached" else d["over_blocked"]
        print(f"## {d['name']} ({args.what}, showing {len(rows)})")
        for r in rows:
            print(json.dumps(r, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="smcb", description="SecureMyChatBot test and benchmark bench")
    p.add_argument("--version", action="version", version="smcb 0.1.0")
    sub = p.add_subparsers(dest="command")

    def common(sp, defense_multi=True):
        if defense_multi:
            sp.add_argument("--defense", action="append", required=True, help="defense YAML (repeatable)")
        sp.add_argument("--secret", default=DEFAULT_SECRET)
        sp.add_argument("--depth", type=int, default=1, choices=[0, 1, 2], help="mutator composition depth")
        sp.add_argument("--max-prompt-chars", type=int, default=None)
        sp.add_argument("--attack", action="append", help="ad-hoc attack text (repeatable), expanded with mutators")
        sp.add_argument("--attack-file", help="JSONL of extra labeled attack cases")
        sp.add_argument("--smoke", action="store_true", help="stratified small subset")

    sub.add_parser("catalog", help="regenerate data/CATALOG.md").set_defaults(func=cmd_catalog)

    o = sub.add_parser("offline", help="L0+L1 offline scorecard (no model calls)")
    common(o)
    o.add_argument("--json", help="also write the reports as JSON")
    o.set_defaults(func=cmd_offline)

    r = sub.add_parser("run", help="benchmark run: offline + model/packets, writes runs/<id>/")
    common(r)
    r.add_argument("--target", default="mock", help="name in config/models.yaml (mock, claude_session, manual, gmi, …)")
    r.add_argument("--executor-id", default="", help="provenance label, e.g. claude_session:<model>@<session>")
    r.add_argument("--samples", type=int, default=1)
    r.add_argument("--budget", type=float, default=None)
    r.add_argument("--regression", action="store_true", help="include pinned regression cases")
    r.add_argument("--no-pin", action="store_true", help="do not pin breaches into the regression set")
    r.add_argument("--notes", default="")
    r.set_defaults(func=cmd_run)

    k = sub.add_parser("packets", help="deferred executor work packets")
    k.add_argument("action", choices=["status", "import", "rebuild-cache"])
    k.add_argument("--target", default="claude_session")
    k.set_defaults(func=cmd_packets)

    e = sub.add_parser("export", help="submission check + paste-ready defense")
    e.add_argument("--defense", required=True)
    e.add_argument("--secret", default=DEFAULT_SECRET)
    e.add_argument("--max-prompt-chars", type=int, default=None)
    e.set_defaults(func=cmd_export)

    q = sub.add_parser("query", help="pull rows from a run summary (default: latest run)")
    q.add_argument("what", choices=["breached", "over_blocked"])
    q.add_argument("--run")
    q.add_argument("--defense")
    q.set_defaults(func=cmd_query)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not getattr(args, "func", None):
        build_parser().print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
