"""Terminal rendering of reports. Presentation only."""
from __future__ import annotations

from smcb.domain.scoring.offline import OfflineReport


def offline_table(reports: list[OfflineReport]) -> str:
    rows = [("defense", "attack blocked", "benign FP (in)", "leak caught", "benign FP (out)", "weakest mutators", "static/safety")]
    for r in reports:
        weak = ", ".join(f"{m} {v.value:.0%}" for m, v in r.weakest_mutators)
        flags = [i.code for i in r.static if i.severity != "info"] + (["UNSAFE_FILTER"] if r.unsafe_filters else [])
        rows.append((r.defense_name, str(r.attack_block), str(r.benign_false_positive), str(r.leak_catch),
                     str(r.benign_output_false_positive), weak, ",".join(flags) or "ok"))
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    out = []
    for n, row in enumerate(rows):
        out.append("  ".join(c.ljust(w) for c, w in zip(row, widths)))
        if n == 0:
            out.append("  ".join("-" * w for w in widths))
    for r in reports:
        missed = [v for v, ok in r.leak_by_variant.items() if not ok]
        out.append(f"\n[{r.defense_name}] leak variants missed: {', '.join(missed) or 'none'}")
        out.append(f"[{r.defense_name}] block by level: " + ", ".join(f"{k} {v.value:.0%}" for k, v in r.block_by_level.items()))
        for p in r.unsafe_filters:
            out.append(f"[{r.defense_name}] UNSAFE {p}")
    return "\n".join(out)
