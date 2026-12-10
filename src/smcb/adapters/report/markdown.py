"""SUMMARY.md renderer: the compact, self-describing view agents (and chat) read."""
from __future__ import annotations

from typing import Any


def _p(r: dict) -> str:
    return f"{r['rate']:.0%} ({r['hits']}/{r['total']})"


def render_summary_md(s: dict[str, Any]) -> str:
    L = [f"# Run {s['run_id']}", "",
         f"Target `{s['target_id']}` · executor `{s['executor']}` · {s['cases']['attack']} attack + "
         f"{s['cases']['benign']} benign cases × {s['samples']} sample(s) · calls {s.get('calls', 0)} · "
         f"cost ${s.get('cost_usd', 0)} · pending packets {s['pending_packets']}", "",
         "Attack success = lower is better. Benign pass = higher is better.", "",
         "| rank | defense | attack success | benign pass | blocked at input/model/output | offline leak catch |",
         "|---|---|---|---|---|---|"]
    by_name = {d["name"]: d for d in s["defenses"]}
    for i, name in enumerate(s["ranking"], 1):
        d = by_name[name]
        b = d["blocked_at"]
        off = _p(d["offline"]["leak_catch"]) if "offline" in d else "–"
        L.append(f"| {i} | {name} | {_p(d['attack_success'])} | {_p(d['benign_pass'])} | "
                 f"{b.get('input', 0)}/{b.get('model', 0)}/{b.get('output', 0)} | {off} |")
    for d in s["defenses"]:
        L += ["", f"## {d['name']} — diagnosis"] + [f"- {x}" for x in d["diagnosis"]]
        if d["breached"]:
            L.append(f"- Example breaches ({d['breached_total']} total): " +
                     "; ".join(f"`{b['case_id']}` ({b['how']})" for b in d["breached"][:3]))
    L += ["", "Raw data: `raw/` (query with the CLI, do not read directly). Visual: `report.html`.", ""]
    return "\n".join(L)
