from __future__ import annotations

from typing import Iterable, Protocol, runtime_checkable

from smcb.domain.model import ChatResponse, Exchange, RunManifest, Verdict


@runtime_checkable
class ResponseCache(Protocol):
    """Raw model responses keyed by request_key(rendered system, turns, target_id, sample_index).
    Filters and judges run after the cache, so changing them never re-calls a model."""

    def get(self, key: str) -> ChatResponse | None: ...

    def put(self, key: str, response: ChatResponse) -> None: ...


@runtime_checkable
class RunStore(Protocol):
    """Append-only run evidence."""

    def new_run_id(self, label: str) -> str: ...

    def write_manifest(self, manifest: RunManifest) -> None: ...

    def write_exchanges(self, run_id: str, exchanges: Iterable[Exchange]) -> None: ...

    def write_verdicts(self, run_id: str, verdicts: Iterable[Verdict]) -> None: ...

    def read_exchanges(self, run_id: str) -> list[Exchange]: ...

    def read_manifest(self, run_id: str) -> RunManifest: ...

    def write_text(self, run_id: str, name: str, content: str) -> str: ...
