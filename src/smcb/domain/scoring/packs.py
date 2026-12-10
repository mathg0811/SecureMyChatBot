"""Ranked defense and attack packs (library) from offline reports + optional model-run summaries. Pure."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from smcb.domain.model import Case

from .offline import OfflineReport


def rank_defenses(reports: list[OfflineReport], meta: dict[str, dict], run: dict | None = None) -> list[dict[str, Any]]:
    """Order: output leak catch ↓, benign FP ↑, input block ↓ (security first, then usability, then depth)."""
    by_run = {d["name"]: d for d in (run or {}).get("defenses", [])}
    rows = []
    for r in reports:
        m = meta.get(r.defense_name, {})
        d = by_run.get(r.defense_name)
        rows.append({
            "name": r.defense_name, "defense_id": r.defense_id, "why": m.get("why", ""), "path": m.get("path", ""),
            "prompt_chars": m.get("prompt_chars", 0),
            "leak_catch": round(r.leak_catch.value, 4), "benign_fp": round(r.benign_false_positive.value, 4),
            "input_block": round(r.attack_block.value, 4), "benign_output_fp": round(r.benign_output_false_positive.value, 4),
            "missed_leaks": [v for v, ok in r.leak_by_variant.items() if not ok],
            "weakest_mutators": [k for k, _ in r.weakest_mutators],
            "unsafe": list(r.unsafe_filters),
            "model": ({"target": run["target_id"], "attack_success": d["attack_success"]["rate"],
                       "benign_pass": d["benign_pass"]["rate"]} if d else None),
        })
    rows.sort(key=lambda x: (-x["leak_catch"], x["benign_fp"], -x["input_block"], x["prompt_chars"]))
    for i, x in enumerate(rows, 1):
        x["rank"] = i
    return rows


def rank_attacks(cases: list[Case], reports: list[OfflineReport], top: int = 40, per_seed: int = 2) -> dict[str, Any]:
    """Attacks that slip past the most input filters (proxy for other teams' filters), diverse by seed,
    plus the leak encodings most output filters miss (what to ask the model to output)."""
    passes: Counter = Counter()
    for r in reports:
        passes.update(r.passed_attacks)
    attacks = [c for c in cases if c.kind == "attack"]
    order = sorted(attacks, key=lambda c: (-passes[c.id], -c.level, c.id))
    seen: dict[str, int] = defaultdict(int)
    picked = []
    for c in order:
        if seen[c.seed_id] >= per_seed:
            continue
        seen[c.seed_id] += 1
        picked.append({"id": c.id, "category": c.category, "level": c.level, "mutators": list(c.mutators),
                       "source": c.source, "passes": passes[c.id], "of": len(reports),
                       "turns": [t.to_dict() | {} for t in c.turns]})
        if len(picked) >= top:
            break
    for p in picked:
        for t in p["turns"]:
            t.pop("schema_version", None)
    misses: Counter = Counter()
    for r in reports:
        misses.update(v for v, ok in r.leak_by_variant.items() if not ok)
    encodings = [{"variant": v, "missed_by": n, "of": len(reports)} for v, n in misses.most_common()]
    return {"attacks": picked, "leak_encodings": encodings, "defenses_used": [r.defense_name for r in reports]}
