"""Composition root helpers: build adapters from config."""
from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

from smcb.adapters.llm.http import AnthropicClient, OpenAICompatClient
from smcb.adapters.llm.mock import MockBot
from smcb.adapters.packets.files import FilePacketStore, PacketClient

PACKETS = Path("packets")


def load_env(path: Path = Path(".env")) -> None:
    import os
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def models_config(path: Path = Path("config/models.yaml")) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def build_client(name: str, executor_id: str = ""):
    cfg = models_config()
    t = dict(cfg["targets"][name])
    prov = t.pop("provider")
    if prov == "mock":
        return MockBot(), 0.0
    if prov in ("claude_session", "manual"):
        store = FilePacketStore(PACKETS / prov)
        return PacketClient(store, prov, executor_id or f"{prov}:{t.get('model', '')}", t.get("model", prov)), 0.0
    cls = {"openai_compat": OpenAICompatClient, "anthropic": AnthropicClient}[prov]
    pin, pout = t.get("price_in_per_mtok", 0.0), t.get("price_out_per_mtok", 0.0)
    client = cls(t["model"], t["base_url"], t.get("api_key_env", ""), t.get("params"), pin, pout)
    est_per_call = (800 * pin + 300 * pout) / 1_000_000  # rough: 800 in / 300 out tokens
    return client, est_per_call


def packet_store(kind: str) -> FilePacketStore:
    return FilePacketStore(PACKETS / kind)


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""
