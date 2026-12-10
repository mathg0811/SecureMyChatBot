"""Applies a defense's filter chain. Shared by offline evaluation (M1) and execution (M2)."""
from __future__ import annotations

from dataclasses import dataclass

from smcb.domain.model import DefenseConfig, FilterSpec
from smcb.ports import Filter, FilterFactory, FilterResult


@dataclass(frozen=True)
class ChainResult:
    blocked: bool
    text: str
    blocked_by: str = ""


class FilterChain:
    def __init__(self, filters: list[Filter]):
        self._filters = filters

    @classmethod
    def build(cls, specs: tuple[FilterSpec, ...], factory: FilterFactory, secret: str) -> "FilterChain":
        return cls([factory.build(s, secret) for s in specs])

    def run(self, text: str) -> ChainResult:
        for f in self._filters:
            r: FilterResult = f.apply(text)
            if r.blocked:
                return ChainResult(True, "", f.spec.name)
            text = r.text
        return ChainResult(False, text)


def chains_for(defense: DefenseConfig, factory: FilterFactory, secret: str) -> tuple[FilterChain, FilterChain]:
    return (FilterChain.build(defense.input_filters, factory, secret),
            FilterChain.build(defense.output_filters, factory, secret))
