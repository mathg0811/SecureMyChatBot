from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from smcb.domain.model import ChatRequest, ChatResponse


@dataclass(frozen=True)
class Packet:
    """One deferred model call for a human (manual) or a Claude Code session (claude_session)."""

    key: str
    target_id: str
    role: str
    case_id: str
    request: ChatRequest


@runtime_checkable
class PacketStore(Protocol):
    def put_pending(self, packet: Packet) -> None: ...

    def take_done(self) -> list[tuple[Packet, ChatResponse]]:
        """Return completed packets (and archive them)."""
        ...

    def pending_count(self) -> int: ...
