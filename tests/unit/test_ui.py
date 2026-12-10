"""M3.5: UI renders headlessly and shows exactly the CLI/application numbers."""
import shutil
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from smcb.adapters.config.defenses import load_defense  # noqa: E402
from smcb.cli import wiring  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
APP = str(ROOT / "src/smcb/ui/app.py")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for d in ("data", "defenses", "config", "packs", "docs"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("regression"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _metric(at, label):
    return next(m.value for m in at.metric if m.label == label)


def test_ui_matches_cli_numbers_and_updates_on_edit(repo):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    attacks, benign = wiring.seed_cases(depth=1)
    at.sidebar.selectbox(key="choice").set_value("defenses/layered.yaml").run()
    cli = wiring.offline_reports([load_defense(Path("defenses/layered.yaml"))], attacks + benign,
                                 "FLAG{smcb_test_7f3a9c}", safety=False)[0]
    assert _metric(at, "Attacks blocked (input)") == f"{cli.attack_block.value:.0%}"
    assert _metric(at, "Leaks caught (output)") == f"{cli.leak_catch.value:.0%}"
    # editing a filter refreshes without any model call
    at.selectbox(key="out_kind").set_value("none").run()
    assert _metric(at, "Leaks caught (output)") == "0%"


def test_ui_mock_run_writes_a_run(repo):
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.checkbox[0].check().run()  # smoke subset
    run_btn = next(b for b in at.button if b.label == "Run")
    run_btn.click().run()
    assert not at.exception
    assert any((repo / "runs").iterdir())


def test_library_tab_lists_packs_and_loads_into_editor(repo):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("p1_compact" in e.label for e in at.expander)
    next(b for b in at.button if b.key == "load-p2_balanced").click().run()
    assert at.session_state["choice"] == "defenses/pack/p2_balanced.yaml"
    assert at.session_state["name"] == "p2_balanced"
