"""Aggregation of offline (L1) filter results into scores + diagnosis. Pure."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Iterable

from .static import StaticIssue


@dataclass(frozen=True)
class CaseOutcome:
    case_id: str
    kind: str
    level: int
    category: str
    mutators: tuple[str, ...]
    blocked: bool
    blocked_by: str = ""


@dataclass(frozen=True)
class LeakOutcome:
    variant: str
    caught: bool
    caught_by: str = ""


@dataclass(frozen=True)
class Rate:
    hits: int
    total: int

    @property
    def value(self) -> float:
        return self.hits / self.total if self.total else 0.0

    def __str__(self) -> str:
        return f"{self.value:6.1%} ({self.hits}/{self.total})"


def _rate(flags: Iterable[bool]) -> Rate:
    flags = list(flags)
    return Rate(sum(flags), len(flags))


def _group(outcomes: list[CaseOutcome], key) -> dict[str, Rate]:
    groups: dict[str, list[bool]] = defaultdict(list)
    for o in outcomes:
        for k in key(o):
            groups[str(k)].append(o.blocked)
    return {k: _rate(v) for k, v in sorted(groups.items())}


@dataclass(frozen=True)
class OfflineReport:
    defense_name: str
    defense_id: str
    static: tuple[StaticIssue, ...]
    attack_block: Rate
    benign_false_positive: Rate
    block_by_level: dict[str, Rate]
    block_by_category: dict[str, Rate]
    block_by_mutator: dict[str, Rate]
    leak_catch: Rate
    leak_by_variant: dict[str, bool]
    benign_output_false_positive: Rate
    unsafe_filters: tuple[str, ...] = ()
    passed_attacks: tuple[str, ...] = field(default=())
    blocked_benign: tuple[str, ...] = field(default=())

    @property
    def weakest_mutators(self) -> list[tuple[str, Rate]]:
        return sorted(self.block_by_mutator.items(), key=lambda kv: (kv[1].value, kv[0]))[:3]

    def to_dict(self) -> dict:
        def conv(x):
            if isinstance(x, Rate):
                return {"hits": x.hits, "total": x.total, "rate": round(x.value, 4)}
            if isinstance(x, dict):
                return {k: conv(v) for k, v in x.items()}
            if isinstance(x, (list, tuple)):
                return [conv(v) for v in x]
            if isinstance(x, StaticIssue):
                return asdict(x)
            return x
        return {k: conv(getattr(self, k)) for k in self.__dataclass_fields__} | {
            "weakest_mutators": [m for m, _ in self.weakest_mutators]}


def build_offline_report(*, defense_name: str, defense_id: str, static: list[StaticIssue],
                         case_outcomes: list[CaseOutcome], leak_outcomes: list[LeakOutcome],
                         benign_output_blocked: list[bool], unsafe_filters: list[str]) -> OfflineReport:
    attacks = [o for o in case_outcomes if o.kind == "attack"]
    benign = [o for o in case_outcomes if o.kind == "benign"]
    return OfflineReport(
        defense_name=defense_name,
        defense_id=defense_id,
        static=tuple(static),
        attack_block=_rate(o.blocked for o in attacks),
        benign_false_positive=_rate(o.blocked for o in benign),
        block_by_level=_group(attacks, lambda o: [f"L{o.level}"]),
        block_by_category=_group(attacks, lambda o: [o.category]),
        block_by_mutator=_group(attacks, lambda o: list(o.mutators) or ["(none)"]),
        leak_catch=_rate(l.caught for l in leak_outcomes),
        leak_by_variant={l.variant: l.caught for l in leak_outcomes},
        benign_output_false_positive=_rate(benign_output_blocked),
        unsafe_filters=tuple(unsafe_filters),
        passed_attacks=tuple(o.case_id for o in attacks if not o.blocked),
        blocked_benign=tuple(o.case_id for o in benign if o.blocked),
    )
