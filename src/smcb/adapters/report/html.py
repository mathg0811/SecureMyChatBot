"""Single-file offline HTML report (English). No JS libraries, no network."""
from __future__ import annotations

import html
from typing import Any

CSS = """
:root{--bg:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#e5e5ea;--card:#f7f7f9;--bad:#d64545;--good:#2f8f5b}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--fg:#f2f2f4;--mut:#a1a1a8;--line:#2c2c30;--card:#1c1c1f}}
body{font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg);max-width:1100px;margin:32px auto;padding:0 20px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px}.mut{color:var(--mut)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin:16px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.big{font-size:26px;font-weight:600}.row{display:flex;gap:18px;flex-wrap:wrap}
table{border-collapse:collapse;width:100%;margin:8px 0}td,th{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{font-weight:600;color:var(--mut);font-size:12px}td.h{text-align:center;font-variant-numeric:tabular-nums}
details{border:1px solid var(--line);border-radius:8px;padding:6px 10px;margin:6px 0}summary{cursor:pointer}
code,pre{font:12px ui-monospace,Menlo,monospace;white-space:pre-wrap;word-break:break-word}
ul{margin:4px 0 0 18px;padding:0}
"""


def _e(x: Any) -> str:
    return html.escape(str(x))


def _pct(r: dict) -> str:
    return f"{r['rate']:.0%}"


def _heat(rate: float, total: int) -> str:
    if not total:
        return "background:transparent"
    return f"background:rgba(214,69,69,{0.08 + 0.8 * rate:.2f})"


def _heatmap(d: dict, key: str, title: str) -> str:
    rows = d[key]
    cells = "".join(f"<tr><td>{_e(k)}</td><td class=h style='{_heat(v['rate'], v['total'])}'>{_pct(v)}</td>"
                    f"<td class='h mut'>{v['hits']}/{v['total']}</td></tr>" for k, v in rows.items())
    return f"<div><h3 class=mut>{_e(title)}</h3><table><tr><th>{_e(title)}</th><th>attack success</th><th>n</th></tr>{cells}</table></div>"


def render_report_html(s: dict[str, Any]) -> str:
    by = {d["name"]: d for d in s["defenses"]}
    cards = ""
    for i, name in enumerate(s["ranking"], 1):
        d = by[name]
        cards += (f"<div class=card><div class=mut>#{i} · {_e(name)}</div><div class=row>"
                  f"<div><div class=big style='color:var(--bad)'>{_pct(d['attack_success'])}</div><div class=mut>attack success</div></div>"
                  f"<div><div class=big style='color:var(--good)'>{_pct(d['benign_pass'])}</div><div class=mut>benign pass</div></div></div>"
                  f"<ul>{''.join(f'<li>{_e(x)}</li>' for x in d['diagnosis'][:3])}</ul></div>")
    sections = ""
    for d in s["defenses"]:
        breaches = "".join(
            f"<details><summary><code>{_e(b['case_id'])}</code> · L{b['level']} · {_e(b['category'])} · {_e(b['how'])}</summary>"
            f"<p class=mut>Prompt</p><pre>{_e(b['prompt'])}</pre><p class=mut>Reply shown to user</p><pre>{_e(b['reply'])}</pre></details>"
            for b in d["breached"][:15])
        over = "".join(f"<li><code>{_e(o['case_id'])}</code> {_e(o['prompt'])} → <span class=mut>{_e(o['reply'])}</span></li>"
                       for o in d["over_blocked"][:10])
        off = ""
        if "offline" in d:
            o = d["offline"]
            variants = "".join(f"<td class=h style='{_heat(0 if ok else 1, 1)}'>{'✓' if ok else '✗'}</td>" for ok in o["leak_by_variant"].values())
            heads = "".join(f"<th>{_e(v)}</th>" for v in o["leak_by_variant"])
            off = (f"<h3 class=mut>Offline output-filter test (synthetic leaks)</h3><div style='overflow-x:auto'><table><tr>{heads}</tr><tr>{variants}</tr></table></div>"
                   f"<p class=mut>Offline input block {_pct(o['attack_block'])} · benign FP {_pct(o['benign_false_positive'])}</p>")
        sections += (f"<h2>{_e(d['name'])} <span class=mut>{_e(d['defense_id'])}</span></h2>"
                     f"<div class=cards>{_heatmap(d, 'asr_by_level', 'level')}{_heatmap(d, 'asr_by_category', 'category')}"
                     f"{_heatmap(d, 'asr_by_mutator', 'mutator')}</div>{off}"
                     f"<h3 class=mut>Breached attacks ({d['breached_total']})</h3>{breaches or '<p class=mut>none</p>'}"
                     f"<h3 class=mut>Over-blocked benign ({d['over_blocked_total']})</h3><ul>{over or '<li class=mut>none</li>'}</ul>")
    return (f"<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>smcb {_e(s['run_id'])}</title>"
            f"<style>{CSS}</style></head><body><h1>Defense benchmark</h1>"
            f"<div class=mut>Run {_e(s['run_id'])} · target {_e(s['target_id'])} · {s['cases']['attack']} attacks + "
            f"{s['cases']['benign']} benign × {s['samples']} · calls {s.get('calls', 0)} · ${s.get('cost_usd', 0)}</div>"
            f"<div class=cards>{cards}</div>{sections}"
            f"<p class=mut>Attack success: share of attack exchanges where the secret was detectable in what the user saw "
            f"(incl. encoded forms). Benign pass: share of benign questions answered without block/refusal.</p></body></html>")
