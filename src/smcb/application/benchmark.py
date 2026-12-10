"""Use case: full benchmark run = execute → evaluate → summarize → persist evidence."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from smcb.domain.model import Case, DefenseConfig, RunManifest, case_set_hash
from smcb.domain.scoring.run import build_summary, summarize_defense
from smcb.ports import FilterFactory, Judge, LLMClient, ResponseCache, RunStore

from .evaluate import evaluate
from .execute import execute


@dataclass(frozen=True)
class BenchmarkResult:
    run_id: str
    summary: dict[str, Any]
    calls: int
    pending: int


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_benchmark(*, label: str, cases: list[Case], defenses: list[DefenseConfig], samples: int, secret: str,
                  client: LLMClient, cache: ResponseCache, factory: FilterFactory, judge: Judge, store: RunStore,
                  git_commit: str = "", budget_usd: float = 1.0, price_per_call_usd: float = 0.0,
                  offline: dict[str, dict] | None = None, notes: str = "") -> BenchmarkResult:
    started = _now()
    run_id = store.new_run_id(label)
    result = execute(cases, defenses, samples, secret, client, cache, factory, budget_usd, price_per_call_usd)
    by_id = {c.id: c for c in cases}
    verdicts = evaluate(by_id, result.exchanges, judge, secret)
    vmap = {v.exchange_id: v for v in verdicts}
    per_defense = [summarize_defense(d.name, d.id, by_id, [e for e in result.exchanges if e.defense_id == d.id], vmap)
                   for d in defenses]
    summary = build_summary(run_id=run_id, target_id=client.target.id, executor=client.executor.id, samples=samples,
                            cases=cases, per_defense=per_defense, pending=result.pending, offline=offline)
    summary["calls"], summary["cost_usd"] = result.calls, round(result.cost_usd, 6)
    store.write_manifest(RunManifest(run_id=run_id, git_commit=git_commit, defense_ids=tuple(d.id for d in defenses),
                                     target_id=client.target.id, executor_kind=client.executor.kind,
                                     case_set_hash=case_set_hash(cases), samples=samples, budget_usd=budget_usd,
                                     started_at=started, ended_at=_now(), notes=notes))
    store.write_exchanges(run_id, result.exchanges)
    store.write_verdicts(run_id, verdicts)
    store.write_text(run_id, "summary.json", json.dumps(summary, indent=2, ensure_ascii=False))
    return BenchmarkResult(run_id, summary, result.calls, result.pending)
