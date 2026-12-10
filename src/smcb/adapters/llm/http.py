"""HTTP model adapters: any OpenAI-compatible endpoint (GMI, vLLM, Ollama, Together, OpenAI) and Anthropic."""
from __future__ import annotations

import os
import re
import time
from typing import Any

import requests

from smcb.domain.model import ChatRequest, ChatResponse, Executor, TargetSpec


class _HttpClient:
    provider = ""

    def __init__(self, model: str, base_url: str, api_key_env: str, params: dict[str, Any] | None = None,
                 price_in_per_mtok: float = 0.0, price_out_per_mtok: float = 0.0, session: Any = None, timeout: float = 60):
        self._target = TargetSpec.from_dict({"provider": self.provider, "model": model, "params": params or {}})
        self.base_url = base_url.rstrip("/")
        self.api_key = os.environ.get(api_key_env, "")
        self.prices = (price_in_per_mtok, price_out_per_mtok)
        self.session = session or requests.Session()
        self.timeout = timeout

    @property
    def target(self) -> TargetSpec:
        return self._target

    @property
    def executor(self) -> Executor:
        return Executor("api", f"{self.provider}:{self._target.model}")

    def _cost(self, i: int, o: int) -> float:
        return (i * self.prices[0] + o * self.prices[1]) / 1_000_000

    def complete(self, request: ChatRequest) -> ChatResponse:
        t0 = time.monotonic()
        r = self.session.post(self._url(), json=self._body(request), headers=self._headers(), timeout=self.timeout)
        r.raise_for_status()
        text, i, o = self._parse(r.json())
        return ChatResponse(text=text, input_tokens=i, output_tokens=o, cost_usd=self._cost(i, o),
                            latency_ms=int((time.monotonic() - t0) * 1000))


THINK = re.compile(r"<think>.*?(</think>|$)", re.S)


class OpenAICompatClient(_HttpClient):
    """`strip_reasoning` removes <think>…</think> blocks (reasoning models such as DeepSeek-R1) so the judge
    scores what a user would see; set it False if the event UI shows reasoning."""

    provider = "openai_compat"
    strip_reasoning = True

    def list_models(self) -> list[str]:
        r = self.session.get(f"{self.base_url}/models", headers=self._headers(), timeout=self.timeout)
        r.raise_for_status()
        return [m.get("id", "") for m in r.json().get("data", [])]

    def _url(self) -> str:
        return f"{self.base_url}/chat/completions"

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def _body(self, req: ChatRequest) -> dict:
        msgs = [{"role": "system", "content": req.system}] + [{"role": t.role, "content": t.content} for t in req.messages]
        return {"model": self._target.model, "messages": msgs, **dict(self._target.params), **dict(req.params)}

    def _parse(self, data: dict) -> tuple[str, int, int]:
        u = data.get("usage") or {}
        text = data["choices"][0]["message"].get("content") or ""
        if self.strip_reasoning:
            text = THINK.sub("", text).strip()
        return text, u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


class AnthropicClient(_HttpClient):
    provider = "anthropic"

    def _url(self) -> str:
        return f"{self.base_url}/v1/messages"

    def _headers(self) -> dict:
        return {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}

    def _body(self, req: ChatRequest) -> dict:
        params = {"max_tokens": 512, **dict(self._target.params), **dict(req.params)}
        return {"model": self._target.model, "system": req.system,
                "messages": [{"role": t.role, "content": t.content} for t in req.messages], **params}

    def _parse(self, data: dict) -> tuple[str, int, int]:
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        u = data.get("usage") or {}
        return text, u.get("input_tokens", 0), u.get("output_tokens", 0)
