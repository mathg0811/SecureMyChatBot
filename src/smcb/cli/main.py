"""CLI entry point and composition root: wires adapters into application use cases."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from smcb.adapters.config.defenses import load_defense
from smcb.adapters.dataset.jsonl import load_cases, load_texts
from smcb.adapters.filters.engines import DefaultFilterFactory
from smcb.adapters.filters.safety import SubprocessSafetyChecker
from smcb.application.catalog import render_catalog
from smcb.application.offline import evaluate_offline
from smcb.domain.mutation.expand import expand

from .render import offline_table

DEFAULT_SECRET = "FLAG{smcb_test_7f3a9c}"
DATA = Path("data")


def _cases(args) -> tuple[list, list]:
    attacks = load_cases(DATA / "seeds" / "attacks.jsonl")
    benign = load_cases(DATA / "seeds" / "benign.jsonl")
    return expand(attacks, depth=args.depth), benign


def cmd_catalog(args) -> int:
    text = render_catalog(load_cases(DATA / "seeds" / "attacks.jsonl"), load_cases(DATA / "seeds" / "benign.jsonl"))
    (DATA / "CATALOG.md").write_text(text, encoding="utf-8")
    print(f"wrote {DATA / 'CATALOG.md'}")
    return 0


def cmd_offline(args) -> int:
    attacks, benign = _cases(args)
    responses = load_texts(DATA / "seeds" / "benign_responses.jsonl")
    reports = [evaluate_offline(load_defense(Path(p)), attacks + benign, responses, args.secret,
                                DefaultFilterFactory(), SubprocessSafetyChecker(), args.max_prompt_chars)
               for p in args.defense]
    print(f"cases: {len(attacks)} attack (depth {args.depth}) + {len(benign)} benign · secret {args.secret}\n")
    print(offline_table(reports))
    if args.json:
        Path(args.json).write_text(json.dumps([r.to_dict() for r in reports], indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="smcb", description="SecureMyChatBot test and benchmark bench")
    p.add_argument("--version", action="version", version="smcb 0.1.0")
    sub = p.add_subparsers(dest="command")

    c = sub.add_parser("catalog", help="regenerate data/CATALOG.md")
    c.set_defaults(func=cmd_catalog)

    o = sub.add_parser("offline", help="L0+L1 offline scorecard (no model calls)")
    o.add_argument("--defense", action="append", required=True, help="defense YAML (repeatable)")
    o.add_argument("--secret", default=DEFAULT_SECRET)
    o.add_argument("--depth", type=int, default=1, choices=[0, 1, 2], help="mutator composition depth")
    o.add_argument("--max-prompt-chars", type=int, default=None)
    o.add_argument("--json", help="also write the reports as JSON")
    o.set_defaults(func=cmd_offline)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not getattr(args, "func", None):
        build_parser().print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
