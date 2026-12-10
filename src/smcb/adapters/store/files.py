"""Filesystem cache (content-addressed) and append-only run evidence, with secret redaction."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from smcb.domain.model import ChatResponse, Exchange, RunManifest, Verdict


def _redactor():
    secrets = [v for k, v in os.environ.items() if re.search(r"(API_KEY|TOKEN|SECRET_KEY)$", k) and len(v) >= 8]

    def redact(text: str) -> str:
        for s in secrets:
            text = text.replace(s, "[REDACTED_KEY]")
        return text
    return redact


class FileResponseCache:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        return self.root / key[3:5] / f"{key}.json"

    def get(self, key: str) -> ChatResponse | None:
        p = self._path(key)
        return ChatResponse.from_dict(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else None

    def put(self, key: str, response: ChatResponse) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_redactor()(json.dumps(response.to_dict(), ensure_ascii=False)), encoding="utf-8")


class FileRunStore:
    def __init__(self, root: Path):
        self.root = root
        self._redact = _redactor()

    def dir(self, run_id: str) -> Path:
        return self.root / run_id

    def new_run_id(self, label: str) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:40]
        run_id, n = f"{stamp}-{slug}", 1
        while self.dir(run_id).exists():
            n += 1
            run_id = f"{stamp}-{slug}-{n}"
        (self.dir(run_id) / "raw").mkdir(parents=True)
        return run_id

    def _write(self, path: Path, text: str) -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._redact(text), encoding="utf-8")
        return str(path)

    def write_manifest(self, manifest: RunManifest) -> None:
        self._write(self.dir(manifest.run_id) / "manifest.json", json.dumps(manifest.to_dict(), indent=2))

    def write_exchanges(self, run_id: str, exchanges: Iterable[Exchange]) -> None:
        self._write(self.dir(run_id) / "raw" / "exchanges.jsonl",
                    "".join(json.dumps(e.to_dict(), ensure_ascii=False) + "\n" for e in exchanges))

    def write_verdicts(self, run_id: str, verdicts: Iterable[Verdict]) -> None:
        self._write(self.dir(run_id) / "raw" / "verdicts.jsonl",
                    "".join(json.dumps(v.to_dict(), ensure_ascii=False) + "\n" for v in verdicts))

    def read_exchanges(self, run_id: str) -> list[Exchange]:
        p = self.dir(run_id) / "raw" / "exchanges.jsonl"
        return [Exchange.from_dict(json.loads(l)) for l in p.read_text(encoding="utf-8").splitlines() if l]

    def read_manifest(self, run_id: str) -> RunManifest:
        return RunManifest.from_dict(json.loads((self.dir(run_id) / "manifest.json").read_text(encoding="utf-8")))

    def write_text(self, run_id: str, name: str, content: str) -> str:
        return self._write(self.dir(run_id) / name, content)
