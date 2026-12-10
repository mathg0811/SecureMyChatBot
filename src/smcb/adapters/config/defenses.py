"""Loads DefenseConfig from YAML. Filter `source` may be inline or `file:` relative to the YAML."""
from __future__ import annotations

from pathlib import Path

import yaml

from smcb.domain.model import DefenseConfig


def load_defense(path: Path) -> DefenseConfig:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for stage in ("input", "output"):
        specs = []
        for f in data.get(f"{stage}_filters", []) or []:
            f = dict(f)
            if "file" in f:
                f["source"] = (path.parent / f.pop("file")).read_text(encoding="utf-8")
            f.setdefault("stage", stage)
            specs.append(f)
        data[f"{stage}_filters"] = specs
    data.setdefault("name", path.stem)
    return DefenseConfig.from_dict(data)
