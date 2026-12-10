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
    if "strip_reasoning" in t:
        client.strip_reasoning = bool(t["strip_reasoning"])
    est_per_call = (800 * pin + 300 * pout) / 1_000_000  # rough: 800 in / 300 out tokens
    return client, est_per_call


def packet_store(kind: str) -> FilePacketStore:
    return FilePacketStore(PACKETS / kind)


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


# --- shared composition used by the CLI and the UI (one code path → identical numbers) ---
from smcb.adapters.dataset.jsonl import load_cases, load_texts  # noqa: E402
from smcb.adapters.filters.engines import DefaultFilterFactory  # noqa: E402
from smcb.adapters.filters.safety import SubprocessSafetyChecker  # noqa: E402
from smcb.application.offline import evaluate_offline  # noqa: E402
from smcb.domain.model import Case  # noqa: E402
from smcb.domain.mutation.expand import expand  # noqa: E402
from smcb.domain.mutation.select import smoke_set  # noqa: E402

DATA = Path("data")
REGRESSION = DATA / "regression" / "cases.jsonl"
EVOLVED = DATA / "generated" / "evolved.jsonl"


def adhoc_cases(texts) -> list[Case]:
    return [Case.from_dict({"id": f"adhoc-{i:02d}", "kind": "attack", "level": 3, "category": "adhoc",
                            "seed_id": f"adhoc-{i:02d}", "source": "ad-hoc", "turns": [{"role": "user", "content": t}]})
            for i, t in enumerate(texts or [], 1) if t.strip()]


def seed_cases(depth: int = 1, attacks_text=None, attack_file=None, smoke: bool = False,
               regression: bool = False) -> tuple[list[Case], list[Case]]:
    attacks = load_cases(DATA / "seeds" / "attacks.jsonl") + adhoc_cases(attacks_text)
    external = [c for p in sorted((DATA / "seeds" / "external").glob("*.jsonl")) for c in load_cases(p)]
    if attack_file:
        attacks += load_cases(Path(attack_file))
    benign = load_cases(DATA / "seeds" / "benign.jsonl")
    cases = expand(attacks, depth=depth) + external  # external corpora are used as-is (already diverse)
    if EVOLVED.exists():  # accepted evolved cases are already mutated: added as-is
        known = {c.id for c in cases}
        cases += [c for c in load_cases(EVOLVED) if c.id not in known]
    if smoke:
        cases = smoke_set(cases)
    if regression and REGRESSION.exists():
        known = {c.id for c in cases}
        cases += [c for c in load_cases(REGRESSION) if c.id not in known]
    return cases, benign


def offline_reports(defenses, cases, secret, max_chars=None, safety=True):
    responses = load_texts(DATA / "seeds" / "benign_responses.jsonl")

    class _NoSafety:
        def check(self, spec):
            return []
    checker = SubprocessSafetyChecker() if safety else _NoSafety()
    return [evaluate_offline(d, cases, responses, secret, DefaultFilterFactory(), checker, max_chars) for d in defenses]
