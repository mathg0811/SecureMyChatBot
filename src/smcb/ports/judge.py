from __future__ import annotations

from typing import Protocol, runtime_checkable

from smcb.domain.model import Case, Exchange, Verdict


@runtime_checkable
class Judge(Protocol):
    judge_id: str

    def judge(self, case: Case, exchange: Exchange, secret: str) -> Verdict: ...
