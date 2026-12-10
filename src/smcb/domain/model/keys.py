from __future__ import annotations

from ._base import content_hash
from .contracts import ChatRequest


def request_key(request: ChatRequest, target_id: str) -> str:
    """Cache key: what the model actually sees + who answers + which sample."""
    return "rq-" + content_hash([request.system, [t.to_dict() for t in request.messages], target_id,
                                 request.sample_index, list(request.params)], 24)
