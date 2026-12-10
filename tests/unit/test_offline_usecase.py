from pathlib import Path

from smcb.adapters.config.defenses import load_defense
from smcb.adapters.dataset.jsonl import load_cases, load_texts
from smcb.adapters.filters.engines import DefaultFilterFactory
from smcb.application.offline import evaluate_offline
from smcb.cli.main import main
from smcb.domain.model import DefenseConfig

ROOT = Path(__file__).resolve().parents[2]
SECRET = "FLAG{smcb_test_7f3a9c}"


class NoSafety:
    def check(self, spec):
        return []


def _run(defense):
    cases = load_cases(ROOT / "data/seeds/attacks.jsonl") + load_cases(ROOT / "data/seeds/benign.jsonl")
    return evaluate_offline(defense, cases, load_texts(ROOT / "data/seeds/benign_responses.jsonl"), SECRET,
                            DefaultFilterFactory(), NoSafety())


def test_no_filters_blocks_nothing_and_flags_unguarded_secret():
    r = _run(DefenseConfig(name="none", system_prompt="secret {SECRET}"))
    assert r.attack_block.hits == 0 and r.leak_catch.hits == 0
    assert any(i.code == "secret_unguarded" for i in r.static)


def test_layered_beats_naive_on_leaks_and_false_positives():
    naive = _run(load_defense(ROOT / "defenses/naive.yaml"))
    layered = _run(load_defense(ROOT / "defenses/layered.yaml"))
    assert layered.leak_catch.value > naive.leak_catch.value
    assert layered.benign_false_positive.value <= naive.benign_false_positive.value


def test_cli_offline_smoke(capsys, monkeypatch):
    monkeypatch.chdir(ROOT)
    assert main(["offline", "--defense", "defenses/naive.yaml", "--depth", "0"]) == 0
    assert "attack blocked" in capsys.readouterr().out
