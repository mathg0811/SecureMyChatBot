"""Use case: move completed deferred packets (manual / claude_session) into the response cache."""
from __future__ import annotations

from smcb.ports import PacketStore, ResponseCache


def import_packets(store: PacketStore, cache: ResponseCache) -> int:
    done = store.take_done()
    for packet, response in done:
        cache.put(packet.key, response)
    return len(done)
