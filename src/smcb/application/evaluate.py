"""Use case: judge exchanges. Separate from execution, so re-judging never calls a model."""
from __future__ import annotations

from smcb.domain.model import Case, Exchange, Verdict
from smcb.ports import Judge


def evaluate(cases: dict[str, Case], exchanges: list[Exchange], judge: Judge, secret: str) -> list[Verdict]:
    return [judge.judge(cases[e.case_id], e, secret) for e in exchanges if e.case_id in cases]
