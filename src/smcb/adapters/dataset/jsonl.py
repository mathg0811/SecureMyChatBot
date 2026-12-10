"""Loads labeled seed cases and response samples from JSONL files."""
from __future__ import annotations

import json
from pathlib import Path

from smcb.domain.model import Case

REQUIRED = ("id", "kind", "level", "category", "source")


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{n}: {e}") from e
    return rows


def load_cases(path: Path) -> list[Case]:
    cases = []
    for row in read_jsonl(path):
        missing = [k for k in REQUIRED if k not in row]
        if missing:
            raise ValueError(f"{path}: {row.get('id')}: missing labels {missing}")
        turns = row.get("turns") or [{"role": "user", "content": row["text"]}]
        cases.append(Case.from_dict({**row, "turns": turns, "seed_id": row.get("seed_id", row["id"])}))
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate ids")
    return cases


def load_texts(path: Path) -> list[str]:
    return [row["text"] for row in read_jsonl(path)]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
