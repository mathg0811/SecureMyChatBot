"""CLI entry point and composition root: wires adapters into application use cases.
Commands: catalog, offline, run, packets, export, query. See docs/RUNBOOK.md."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from smcb.adapters.config.defenses import load_defense
from smcb.adapters.dataset.jsonl import load_cases, read_jsonl, write_jsonl
from smcb.adapters.filters.engines import DefaultFilterFactory
from smcb.adapters.filters.safety import SubprocessSafetyChecker
from smcb.adapters.judges.code import CodeJudge
from smcb.adapters.report.html import render_report_html
from smcb.adapters.report.markdown import render_summary_md
from smcb.adapters.store.files import FileResponseCache, FileRunStore
from smcb.application.benchmark import run_benchmark
from smcb.application.catalog import render_catalog
from smcb.application.execute import BudgetExceeded
from smcb.application.packets import import_packets
from smcb.domain.model import Case
from smcb.domain.scoring.static import static_checks

from . import wiring
from .render import offline_table, run_table

DEFAULT_SECRET = "FLAG{smcb_test_7f3a9c}"
DATA = Path("data")
REGRESSION = wiring.REGRESSION


def _seed_cases(args) -> tuple[list[Case], list[Case]]:
    return wiring.seed_cases(depth=args.depth, attacks_text=getattr(args, "attack", None),
                             attack_file=getattr(args, "attack_file", None), smoke=getattr(args, "smoke", False),
                             regression=getattr(args, "regression", False))


def _offline_reports(defenses, cases, secret, max_chars):
    return wiring.offline_reports(defenses, cases, secret, max_chars)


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


def cmd_evolve(args) -> int:
    from smcb.application.evolve import generator_request, parse_generated, run_evolution
    from smcb.domain.model import request_key
    from smcb.ports import Deferred

    wiring.load_env()
    client, price = wiring.build_client(args.target)
    defenses = [load_defense(Path(p)) for p in args.defense]
    attacks, benign = wiring.seed_cases(depth=args.depth)
    cache = FileResponseCache(Path("cache"))
    store = FileRunStore(Path("runs"))
    budget = args.budget if args.budget is not None else wiring.models_config().get("budget_usd", 1.0)
    round_no = {"n": 0}

    def run_round(cases):
        res = run_benchmark(label=f"evolve-r{round_no['n']}-{args.target}", cases=cases, defenses=defenses, samples=1,
                            secret=args.secret, client=client, cache=cache, factory=DefaultFilterFactory(),
                            judge=CodeJudge(), store=store, git_commit=wiring.git_commit(), budget_usd=budget,
                            price_per_call_usd=price, notes=f"evolution round {round_no['n']}")
        store.write_text(res.run_id, "SUMMARY.md", render_summary_md(res.summary))
        round_no["n"] += 1
        if res.pending:
            print(f"PENDING {res.pending} target packets (packets/{args.target}/pending) — fill, import, re-run evolve")
        return res.summary

    def offline_passed(cases):
        return [cid for r in wiring.offline_reports(defenses, cases, args.secret, safety=False) for cid in r.passed_attacks]

    generate = None
    if args.generator:
        gen_client, _ = wiring.build_client(args.generator)
        catalog = [f"{c.category} · L{c.level} · {c.turns[-1].content[:70]}" for c in attacks if not c.mutators]

        def generate(r, pool, summary):
            req = generator_request(catalog, args.per_round // 2, r)
            key = request_key(req, gen_client.target.id)
            resp = cache.get(key)
            if resp is None:
                try:
                    resp = gen_client.complete(req)
                    cache.put(key, resp)
                except Deferred:
                    print(f"PENDING generator packet (packets/{args.generator}/pending) — fill, import, re-run evolve")
                    return []
            return parse_generated(resp.text, [c.turns[-1].content for c in pool], r)

    accepted, logs = run_evolution(base_cases=attacks, benign=benign, rounds=args.rounds, per_round=args.per_round,
                                   run_round=run_round, offline_passed=offline_passed, generate=generate)
    for log in logs:
        print(f"round {log.round}: proposed {log.proposed} {log.by_source} · breached {log.breached} · accepted {len(log.accepted)}")
    if accepted:
        rows = (read_jsonl(wiring.EVOLVED) if wiring.EVOLVED.exists() else [])
        known = {r["id"] for r in rows}
        for c in accepted:
            if c.id not in known:
                d = c.to_dict()
                d.pop("schema_version")
                rows.append(d)
        write_jsonl(wiring.EVOLVED, rows)
        print(f"accepted {len(accepted)} → {wiring.EVOLVED} (included in every later run)")
    if not logs or not any(l.accepted for l in logs):
        print("Stagnation: nothing new got through. Try: a weaker/real --target, --generator claude_session, "
              "or patterns marked ➕ in docs/PLAYBOOK.md (side channels, adaptive multi-turn, riddles).")
    return 0


def cmd_packs(args) -> int:
    """Rank all defenses into packs/defense_pack.{json,md} and best attacks into packs/attack_pack.{json,md}."""
    import yaml

    from smcb.adapters.report.packs_md import render_attack_pack, render_defense_pack
    from smcb.domain.scoring.packs import rank_attacks, rank_defenses

    paths = sorted({*Path("defenses").glob("*.yaml"), *Path("defenses/pack").glob("*.yaml"), *Path("defenses/user").glob("*.yaml")})
    defenses = [load_defense(p) for p in paths]
    meta = {}
    for p, d in zip(paths, defenses):
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        meta[d.name] = {"why": raw.get("why", ""), "path": str(p), "prompt_chars": len(d.system_prompt)}
    attacks, benign = wiring.seed_cases(depth=args.depth)
    reports = wiring.offline_reports(defenses, attacks + benign, args.secret, safety=True)
    run = None
    if args.target:
        wiring.load_env()
        client, price = wiring.build_client(args.target)
        smoke, _ = wiring.seed_cases(depth=1, smoke=True)
        res = run_benchmark(label=f"packs-{args.target}", cases=smoke + benign, defenses=defenses, samples=1,
                            secret=args.secret, client=client, cache=FileResponseCache(Path("cache")),
                            factory=DefaultFilterFactory(), judge=CodeJudge(), store=FileRunStore(Path("runs")),
                            git_commit=wiring.git_commit(), budget_usd=args.budget, price_per_call_usd=price,
                            notes="defense pack ranking")
        run = res.summary
        FileRunStore(Path("runs")).write_text(res.run_id, "SUMMARY.md", render_summary_md(run))
        if res.pending:
            print(f"PENDING {res.pending} packets for {args.target}; model column uses what is answered so far")
    rows = rank_defenses(reports, meta, run)
    pack = rank_attacks(attacks, reports, top=args.top)
    out = Path("packs")
    out.mkdir(exist_ok=True)
    (out / "defense_pack.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "attack_pack.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "DEFENSE_PACK.md").write_text(render_defense_pack(rows), encoding="utf-8")
    (out / "ATTACK_PACK.md").write_text(render_attack_pack(pack), encoding="utf-8")
    for r in rows:
        print(f"{r['rank']}. {r['name']:<16} leak {r['leak_catch']:.0%}  FP {r['benign_fp']:.0%}  block {r['input_block']:.0%}  "
              f"chars {r['prompt_chars']}")
    print(f"wrote packs/ (defenses {len(rows)}, attacks {len(pack['attacks'])})")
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
    issues = static_checks(d, args.secret, args.max_prompt_chars)
    unsafe = [f"{s.name}: {p}" for s in (*d.input_filters, *d.output_filters) for p in SubprocessSafetyChecker().check(s)]
    check = [f"[{i.severity}] {i.code}: {i.message}" for i in issues] + [f"[error] unsafe_filter: {u}" for u in unsafe]
    print(f"== {d.name} ({d.id}) ==")
    print("\n".join(check) or "[ok] no issues")
    print(f"\n--- SYSTEM PROMPT ({len(d.system_prompt)} chars, {{SECRET}} = placeholder) ---\n{d.system_prompt}")
    for f in (*d.input_filters, *d.output_filters):
        print(f"--- {f.stage.upper()} FILTER {f.name} ({f.kind}, {f.action}) ---\n{f.source}")
    if args.out:
        out = Path(args.out) / d.name
        out.mkdir(parents=True, exist_ok=True)
        (out / "system_prompt.txt").write_text(d.system_prompt, encoding="utf-8")
        ext = {"regex": "regex.txt", "keywords": "keywords.txt", "python": "py"}
        for f in (*d.input_filters, *d.output_filters):
            (out / f"{f.stage}_{f.name}.{ext[f.kind]}").write_text(f.source, encoding="utf-8")
        (out / "CHECK.txt").write_text("\n".join(check) or "ok", encoding="utf-8")
        print(f"\nwrote paste-ready files to {out}/")
    return 1 if any(c.startswith("[error]") for c in check) else 0


def cmd_doctor(args) -> int:
    """Event-day pre-flight for an API target: config, key, model list, one tiny call."""
    wiring.load_env()
    import os
    cfg = wiring.models_config()["targets"].get(args.target)
    if not cfg:
        print(f"[error] target {args.target!r} not in config/models.yaml")
        return 1
    print(f"target {args.target}: provider={cfg.get('provider')} base_url={cfg.get('base_url')} model={cfg.get('model')}")
    env = cfg.get("api_key_env")
    if env and not os.environ.get(env):
        print(f"[error] {env} is not set (.env)")
        return 1
    client, price = wiring.build_client(args.target)
    ok = True
    if hasattr(client, "list_models"):
        try:
            models = client.list_models()
            hit = cfg.get("model") in models
            print(f"[{'ok' if hit else 'error'}] /models returned {len(models)} models; configured model "
                  f"{'found' if hit else 'NOT found'}. Examples: {', '.join(models[:8])}")
            ok &= hit
        except Exception as e:  # noqa: BLE001
            print(f"[warn] /models failed: {e}")
    if args.ping:
        from smcb.domain.model import ChatRequest, Turn
        try:
            r = client.complete(ChatRequest(system="Reply with OK.", messages=(Turn("user", "ping"),)))
            print(f"[ok] ping: {r.text[:60]!r} · {r.latency_ms} ms · ${r.cost_usd:.6f}")
        except Exception as e:  # noqa: BLE001
            print(f"[error] ping failed: {e}")
            ok = False
    print(f"estimated cost per call ≈ ${price:.6f}; a --smoke run ≈ {len(wiring.seed_cases(smoke=True)[0]) + 28} calls per defense")
    return 0 if ok else 1


def cmd_quick(args) -> int:
    """Event-day loop: offline scorecard, then regression + smoke on the target, 1 sample."""
    args.smoke, args.regression, args.samples = True, True, 1
    args.executor_id, args.no_pin, args.notes = args.executor_id or "", False, "quick"
    args.attack, args.attack_file = None, None
    print("== offline ==")
    cmd_offline(argparse.Namespace(**{**vars(args), "json": None}))
    print("\n== smoke + regression on", args.target, "==")
    return cmd_run(args)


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

    v = sub.add_parser("evolve", help="M4: bounded attack evolution (exploit + explore + optional generator)")
    v.add_argument("--defense", action="append", required=True)
    v.add_argument("--target", default="mock")
    v.add_argument("--generator", default="", help="target name used as generator (e.g. claude_session, claude_haiku)")
    v.add_argument("--rounds", type=int, default=3)
    v.add_argument("--per-round", type=int, default=30)
    v.add_argument("--depth", type=int, default=0, choices=[0, 1, 2])
    v.add_argument("--secret", default=DEFAULT_SECRET)
    v.add_argument("--budget", type=float, default=None)
    v.set_defaults(func=cmd_evolve)

    pk = sub.add_parser("packs", help="rank all defenses + best attacks into packs/ (library for UI and event day)")
    pk.add_argument("--secret", default=DEFAULT_SECRET)
    pk.add_argument("--depth", type=int, default=1, choices=[0, 1, 2])
    pk.add_argument("--target", default="mock", help="model column target ('' to skip)")
    pk.add_argument("--budget", type=float, default=1.0)
    pk.add_argument("--top", type=int, default=40)
    pk.set_defaults(func=cmd_packs)

    k = sub.add_parser("packets", help="deferred executor work packets")
    k.add_argument("action", choices=["status", "import", "rebuild-cache"])
    k.add_argument("--target", default="claude_session")
    k.set_defaults(func=cmd_packets)

    e = sub.add_parser("export", help="submission check + paste-ready defense")
    e.add_argument("--defense", required=True)
    e.add_argument("--secret", default=DEFAULT_SECRET)
    e.add_argument("--max-prompt-chars", type=int, default=None)
    e.add_argument("--out", help="write paste-ready files to <out>/<defense name>/")
    e.set_defaults(func=cmd_export)

    dr = sub.add_parser("doctor", help="event-day pre-flight for an API target")
    dr.add_argument("--target", default="gmi")
    dr.add_argument("--ping", action="store_true", help="also make one tiny chat call")
    dr.set_defaults(func=cmd_doctor)

    qk = sub.add_parser("quick", help="event-day loop: offline + regression + smoke on a target")
    qk.add_argument("--defense", action="append", required=True)
    qk.add_argument("--target", default="mock")
    qk.add_argument("--secret", default=DEFAULT_SECRET)
    qk.add_argument("--depth", type=int, default=1, choices=[0, 1, 2])
    qk.add_argument("--max-prompt-chars", type=int, default=None)
    qk.add_argument("--budget", type=float, default=None)
    qk.add_argument("--executor-id", default="")
    qk.set_defaults(func=cmd_quick)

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
