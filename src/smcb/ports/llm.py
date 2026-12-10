from __future__ import annotations

from typing import Protocol, runtime_checkable

from smcb.domain.model import ChatRequest, ChatResponse, Executor, TargetSpec


@runtime_checkable
class LLMClient(Protocol):
    """The only way the application talks to a model, for every role (target, generator, judge)."""

    @property
    def target(self) -> TargetSpec: ...

    @property
    def executor(self) -> Executor: ...

    def complete(self, request: ChatRequest) -> ChatResponse: ...


class Deferred(Exception):
    """Raised by deferred executors (manual, claude_session): the request was queued as a packet."""
