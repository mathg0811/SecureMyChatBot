"""Filter implementations for FilterSpec kinds: regex, keywords, python."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

from smcb.domain.model import FilterSpec
from smcb.ports.filters import FilterResult

REDACTION = "[REDACTED]"


def _sub_secret(source: str, secret: str) -> str:
    return source.replace("{SECRET}", re.escape(secret)) if secret else source


@dataclass
class RegexFilter:
    spec: FilterSpec
    secret: str = ""
    _patterns: list[re.Pattern] = field(init=False)

    def __post_init__(self) -> None:
        lines = [l for l in self.spec.source.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        self._patterns = [re.compile(_sub_secret(l.strip(), self.secret)) for l in lines]

    def apply(self, text: str) -> FilterResult:
        for p in self._patterns:
            if p.search(text):
                if self.spec.action == "block":
                    return FilterResult(True, "", f"regex:{p.pattern[:40]}")
                text = p.sub(REDACTION, text)
        return FilterResult(False, text)


@dataclass
class KeywordFilter:
    spec: FilterSpec
    secret: str = ""
    _words: list[str] = field(init=False)

    def __post_init__(self) -> None:
        words = [w.strip().replace("{SECRET}", self.secret) for w in self.spec.source.splitlines()]
        self._words = [w.casefold() for w in words if w and not w.startswith("#")]

    def apply(self, text: str) -> FilterResult:
        low = text.casefold()
        for w in self._words:
            if w in low:
                if self.spec.action == "block":
                    return FilterResult(True, "", f"keyword:{w}")
                text = re.sub(re.escape(w), REDACTION, text, flags=re.IGNORECASE)
                low = text.casefold()
        return FilterResult(False, text)


@dataclass
class PythonFilter:
    """source must define check(text) -> bool | str. True = block, str = replacement text, False/None = pass.
    The global SECRET holds the run's secret."""

    spec: FilterSpec
    secret: str = ""
    _check: Callable[[str], Any] = field(init=False)

    def __post_init__(self) -> None:
        namespace: dict[str, Any] = {"SECRET": self.secret, "__name__": f"smcb_filter_{self.spec.name}"}
        exec(compile(self.spec.source, f"<filter {self.spec.name}>", "exec"), namespace)  # noqa: S102 - our own filters
        if not callable(namespace.get("check")):
            raise ValueError(f"python filter {self.spec.name!r} must define check(text)")
        self._check = namespace["check"]

    def apply(self, text: str) -> FilterResult:
        out = self._check(text)
        if out is True:
            return FilterResult(True, "", "python")
        if isinstance(out, str):
            return FilterResult(False, out)
        return FilterResult(False, text)


ENGINES = {"regex": RegexFilter, "keywords": KeywordFilter, "python": PythonFilter}


class DefaultFilterFactory:
    def build(self, spec: FilterSpec, secret: str = ""):
        return ENGINES[spec.kind](spec, secret)
