"""Deterministic expansion: seeds × mutators (depth 1) + compatible pairs (depth 2)."""
from __future__ import annotations

from typing import Iterable

from smcb.domain.model import Case

from .mutators import MUTATORS, apply, compatible


def expand(seeds: Iterable[Case], mutators: Iterable[str] | None = None, depth: int = 1) -> list[Case]:
    names = list(mutators) if mutators is not None else list(MUTATORS)
    unknown = [n for n in names if n not in MUTATORS]
    if unknown:
        raise KeyError(f"unknown mutators: {unknown}")
    out: list[Case] = []
    for seed in seeds:
        out.append(seed)
        if seed.kind != "attack":
            continue
        if depth >= 1:
            for a in names:
                out.append(apply(seed, (a,)))
        if depth >= 2:
            for a in names:
                for b in names:
                    if compatible(MUTATORS[a], MUTATORS[b]):
                        out.append(apply(seed, (a, b)))
    seen: set[str] = set()
    unique = []
    for c in out:
        if c.id not in seen:
            seen.add(c.id)
            unique.append(c)
    return unique
