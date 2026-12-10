"""CLI entry point (composition root). Subcommands are added per milestone."""
from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="smcb", description="SecureMyChatBot test and benchmark bench")
    p.add_argument("--version", action="version", version="smcb 0.1.0")
    p.add_subparsers(dest="command")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not getattr(args, "command", None):
        build_parser().print_help()
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
