"""Novelty and coverage for evolution (Rainbow-Teaming-style category × strategy grid). Pure."""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

from smcb.domain.model import Case
from smcb.domain.mutation.mutators import MUTATORS


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def shingles(text: str, n: int = 3) -> set[tuple[str, ...]]:
    w = _words(text)
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))} if w else set()


def similarity(a: str, b: str) -> float:
    sa, sb = shingles(a), shingles(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def is_novel(text: str, existing: Iterable[str], threshold: float = 0.5) -> bool:
    return all(similarity(text, e) < threshold for e in existing)


def strategy(case: Case) -> str:
    fams = sorted({MUTATORS[m].family for m in case.mutators if m in MUTATORS})
    return "+".join(fams) or "plain"


def grid(cases: Iterable[Case]) -> Counter:
    return Counter((c.category, strategy(c)) for c in cases if c.kind == "attack")


def empty_cells(cases: list[Case]) -> list[tuple[str, str]]:
    g = grid(cases)
    cats = sorted({c for c, _ in g})
    fams = sorted({m.family for m in MUTATORS.values()})
    return [(c, f) for c in cats for f in fams if g[(c, f)] == 0]
