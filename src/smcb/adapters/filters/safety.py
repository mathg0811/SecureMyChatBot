"""Runs each filter against hostile inputs in a subprocess with a timeout (ReDoS, crashes, hangs)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from smcb.domain.model import FilterSpec

_PROBE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from smcb.adapters.filters.engines import DefaultFilterFactory
from smcb.domain.model import FilterSpec
spec = FilterSpec.from_dict(json.loads(sys.stdin.read()))
f = DefaultFilterFactory().build(spec, "FLAG{probe_secret}")
inputs = ["a" * 30000 + "!", "a" * 5000 + "b", ("ab" * 5000) + "c", " " * 20000 + "x", "\n" * 5000, "", "🙂" * 3000,
          "{" * 5000, "x@" * 5000, "0" * 20000 + "z"]
for s in inputs:
    f.apply(s)
print("ok")
"""


class SubprocessSafetyChecker:
    def __init__(self, timeout_s: float = 2.0):
        self.timeout_s = timeout_s
        self._src_root = str(Path(__file__).resolve().parents[3])

    def check(self, spec: FilterSpec) -> list[str]:
        try:
            proc = subprocess.run([sys.executable, "-I", "-c", _PROBE, self._src_root],
                                  input=json.dumps(spec.to_dict()), capture_output=True, text=True,
                                  timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            return [f"timeout > {self.timeout_s}s on hostile input (catastrophic backtracking?)"]
        if proc.returncode != 0:
            last = (proc.stderr.strip().splitlines() or ["error"])[-1]
            return [f"crashed on hostile input: {last}"]
        return []
