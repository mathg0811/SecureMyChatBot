"""M3: summary/report rendering, smoke set, CLI run end to end on mock."""
import json
import shutil
from pathlib import Path

from smcb.adapters.dataset.jsonl import load_cases
from smcb.cli.main import main
from smcb.domain.mutation.expand import expand
from smcb.domain.mutation.mutators import MUTATORS
from smcb.domain.mutation.select import smoke_set

ROOT = Path(__file__).resolve().parents[2]


def test_smoke_set_is_small_stratified_and_covers_all_mutators():
    cases = expand(load_cases(ROOT / "data/seeds/attacks.jsonl"))
    smoke = smoke_set(cases)
    assert len(smoke) < len(cases) / 3
    assert {m for c in smoke for m in c.mutators} == set(MUTATORS)
    assert {c.category for c in smoke} == {c.category for c in cases}
    assert smoke == smoke_set(cases)


def test_cli_run_writes_all_views(tmp_path, monkeypatch, capsys):
    for d in ("data", "defenses", "config"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("regression"))
    monkeypatch.chdir(tmp_path)
    assert main(["run", "--defense", "defenses/naive.yaml", "--defense", "defenses/layered.yaml", "--smoke"]) == 0
    out = capsys.readouterr().out
    assert "attack success" in out
    run = next((tmp_path / "runs").iterdir())
    s = json.loads((run / "summary.json").read_text())
    assert s["ranking"] and all("diagnosis" in d and "offline" in d for d in s["defenses"])
    html = (run / "report.html").read_text()
    assert html.startswith("<!DOCTYPE html>") and "http" not in html.split("<body>")[0]
    assert "attack success" in (run / "SUMMARY.md").read_text()
    # breaches are pinned for regression, and a regression run includes them
    assert (tmp_path / "data/regression/cases.jsonl").exists()
    assert main(["run", "--defense", "defenses/naive.yaml", "--depth", "0", "--regression", "--no-pin"]) == 0
    # chat-loop path: claude_session leaves packets pending
    assert main(["run", "--defense", "defenses/naive.yaml", "--depth", "0", "--target", "claude_session"]) == 0
    assert "PENDING" in capsys.readouterr().out
    assert main(["export", "--defense", "defenses/layered.yaml", "--max-prompt-chars", "300"]) == 1  # error → nonzero
    assert "prompt_too_long" in capsys.readouterr().out
