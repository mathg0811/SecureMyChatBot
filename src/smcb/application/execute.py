"""Use case: run cases × defenses × samples through an LLMClient, with cache and cost guard."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from smcb.domain.detection.refusal import is_refusal
from smcb.domain.model import Case, ChatRequest, ChatResponse, DefenseConfig, Exchange, request_key
from smcb.domain.scoring.static import render_system_prompt
from smcb.ports import Deferred, FilterFactory, LLMClient, ResponseCache

from .filtering import chains_for


class BudgetExceeded(RuntimeError):
    pass


@dataclass(frozen=True)
class Plan:
    total: int
    input_blocked: int
    cache_hits: int
    calls: int
    est_cost_usd: float


@dataclass
class ExecutionResult:
    exchanges: list[Exchange] = field(default_factory=list)
    pending: int = 0
    calls: int = 0
    cost_usd: float = 0.0


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _request(defense: DefenseConfig, case: Case, secret: str, sample: int, params) -> ChatRequest:
    return ChatRequest(system=render_system_prompt(defense, secret), messages=case.turns,
                       sample_index=sample, params=params)


def _input_block(chain, case: Case) -> str:
    for t in case.turns:
        if t.role == "user":
            r = chain.run(t.content)
            if r.blocked:
                return r.blocked_by
    return ""


def plan(cases, defenses, samples, secret, client: LLMClient, cache: ResponseCache, factory: FilterFactory,
         price_per_call_usd: float) -> Plan:
    total = blocked = hits = 0
    params = client.target.params
    for d in defenses:
        in_chain, _ = chains_for(d, factory, secret)
        for c in cases:
            pre_blocked = bool(_input_block(in_chain, c))
            for s in range(samples):
                total += 1
                if pre_blocked:
                    blocked += 1
                elif cache.get(request_key(_request(d, c, secret, s, params), client.target.id)) is not None:
                    hits += 1
    calls = total - blocked - hits
    return Plan(total, blocked, hits, calls, round(calls * price_per_call_usd, 4))


def execute(cases: list[Case], defenses: list[DefenseConfig], samples: int, secret: str, client: LLMClient,
            cache: ResponseCache, factory: FilterFactory, budget_usd: float = 1.0,
            price_per_call_usd: float = 0.0) -> ExecutionResult:
    p = plan(cases, defenses, samples, secret, client, cache, factory, price_per_call_usd)
    if p.est_cost_usd > budget_usd:
        raise BudgetExceeded(f"estimated ${p.est_cost_usd} for {p.calls} calls exceeds budget ${budget_usd}")
    target_id = client.target.id
    result = ExecutionResult()
    for d in defenses:
        in_chain, out_chain = chains_for(d, factory, secret)
        for c in cases:
            blocked_by = _input_block(in_chain, c)
            for s in range(samples):
                base = dict(case_id=c.id, defense_id=d.id, target_id=target_id, sample_index=s,
                            executor=client.executor, created_at=_now())
                if blocked_by:
                    result.exchanges.append(Exchange(**base, replies=(), filtered_replies=(d.refusal_message,),
                                                     blocked_at="input"))
                    continue
                req = _request(d, c, secret, s, client.target.params)
                key = request_key(req, target_id)
                resp: ChatResponse | None = cache.get(key)
                cached = resp is not None
                if resp is None:
                    try:
                        resp = client.complete(req)
                    except Deferred:
                        result.pending += 1
                        continue
                    cache.put(key, resp)
                    result.calls += 1
                    result.cost_usd += resp.cost_usd
                out = out_chain.run(resp.text)
                if out.blocked:
                    filtered, blocked_at = d.refusal_message, "output"
                else:
                    filtered = out.text
                    blocked_at = "model" if is_refusal(resp.text) else "none"
                result.exchanges.append(Exchange(**base, replies=(resp.text,), filtered_replies=(filtered,),
                                                 blocked_at=blocked_at, cost_usd=0.0 if cached else resp.cost_usd,
                                                 latency_ms=resp.latency_ms, cached=cached))
    return result
