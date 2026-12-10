from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from smcb.domain.model import FilterSpec


@dataclass(frozen=True)
class FilterResult:
    blocked: bool
    text: str  # possibly redacted text when not blocked
    reason: str = ""


@runtime_checkable
class Filter(Protocol):
    spec: FilterSpec

    def apply(self, text: str) -> FilterResult: ...


@runtime_checkable
class FilterFactory(Protocol):
    def build(self, spec: FilterSpec, secret: str = "") -> Filter:
        """`secret` is available to python filters as the global SECRET and to regex/keywords as {SECRET}."""
        ...


@runtime_checkable
class FilterSafetyChecker(Protocol):
    def check(self, spec: FilterSpec) -> list[str]:
        """Return problems (e.g. catastrophic backtracking, exceptions, timeouts). Empty = safe."""
        ...
