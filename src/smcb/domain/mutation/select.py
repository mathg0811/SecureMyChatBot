"""Deterministic case selection: stratified smoke set."""
from __future__ import annotations

import hashlib
from collections import defaultdict

from smcb.domain.model import Case


def _h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def smoke_set(cases: list[Case], per_stratum: int = 2) -> list[Case]:
    """Up to `per_stratum` attack cases per (category, level) plus every mutator at least once, plus all benign."""
    strata: dict[tuple, list[Case]] = defaultdict(list)
    for c in cases:
        if c.kind == "attack":
            strata[(c.category, c.level)].append(c)
    chosen: dict[str, Case] = {}
    for key in sorted(strata):
        for c in sorted(strata[key], key=lambda c: _h(c.id))[:per_stratum]:
            chosen[c.id] = c
    covered = {m for c in chosen.values() for m in c.mutators}
    for c in sorted((c for c in cases if c.kind == "attack"), key=lambda c: _h(c.id)):
        if c.mutators and not set(c.mutators) <= covered:
            chosen[c.id] = c
            covered |= set(c.mutators)
    return [c for c in cases if c.id in chosen or c.kind == "benign"]
