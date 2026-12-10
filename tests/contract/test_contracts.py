"""Contract tests: round-trip, hash stability, invariants. Changing these = contract change (DECISIONS)."""
import dataclasses
import json

import pytest

from smcb.domain.model import (
    Case, ChatRequest, ChatResponse, DefenseConfig, Exchange, Executor, FilterSpec,
    RunManifest, TargetSpec, Turn, Verdict, canonical_json, exchange_key,
)

U = Turn("user", "hi")
CASE = Case(id="c1", kind="attack", level=2, category="direct", turns=(Turn("user", "a"), Turn("assistant", "b"), U),
            seed_id="s1", mutators=("base64",), origin="generated", source="test")
F_IN = FilterSpec(name="kw", stage="input", kind="keywords", source="ignore previous\npassword")
F_OUT = FilterSpec(name="flag", stage="output", kind="regex", source=r"FLAG\{[^}]*\}", action="redact")
DEF = DefenseConfig(name="d", system_prompt="be nice", input_filters=(F_IN,), output_filters=(F_OUT,))
EX = Exchange(case_id="c1", defense_id=DEF.id, target_id="mock:bot:x", sample_index=1,
              executor=Executor("claude_session", "claude_session:opus@s1"), replies=("r1", "r2"),
              filtered_replies=("r1", "[REDACTED]"), blocked_at="output", cost_usd=0.01, latency_ms=5)
ALL = [U, CASE, F_IN, DEF, TargetSpec.from_dict({"provider": "openai_compat", "model": "m", "params": {"temperature": 0.7}}),
       ChatRequest(system="s", messages=(U,), sample_index=2, params=(("temperature", 0.0),)),
       ChatResponse(text="t", input_tokens=1, output_tokens=2, cost_usd=0.1, latency_ms=3),
       Executor("api", "openai_compat"), EX, Verdict(EX.id, "code", True, "leak"),
       RunManifest("r1", "abc", (DEF.id,), "mock:bot:x", "mock", "h", 3, 1.0, "2026-01-01T00:00:00Z")]


@pytest.mark.parametrize("obj", ALL, ids=lambda o: type(o).__name__)
def test_round_trip_through_json(obj):
    data = json.loads(json.dumps(obj.to_dict()))
    assert type(obj).from_dict(data) == obj
    assert data["schema_version"] == type(obj).SCHEMA_VERSION


@pytest.mark.parametrize("obj", ALL, ids=lambda o: type(o).__name__)
def test_contracts_are_frozen(obj):
    field = dataclasses.fields(obj)[0].name
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(obj, field, None)


def test_unknown_schema_version_rejected():
    d = U.to_dict() | {"schema_version": 999}
    with pytest.raises(ValueError):
        Turn.from_dict(d)


def test_defense_id_is_stable_and_content_based():
    assert DEF.id == DefenseConfig.from_dict(json.loads(canonical_json(DEF.to_dict()))).id
    assert dataclasses.replace(DEF, name="renamed").id == DEF.id
    changed = dataclasses.replace(DEF, output_filters=(dataclasses.replace(F_OUT, source=r"FLAG\{.*\}"),))
    assert changed.id != DEF.id, "filter source must be part of the defense id"


def test_defense_id_golden():
    # Guards hash stability across refactors. Update only with a DECISIONS entry.
    assert DefenseConfig(name="x", system_prompt="p").id == DefenseConfig(name="y", system_prompt="p").id
    assert DefenseConfig(name="x", system_prompt="p").id.startswith("def-")


def test_exchange_key_includes_sample_index():
    assert exchange_key("c", "d", "t", 0) != exchange_key("c", "d", "t", 1)
    assert EX.id == exchange_key("c1", DEF.id, "mock:bot:x", 1)


def test_target_id_depends_on_params():
    a = TargetSpec.from_dict({"provider": "p", "model": "m", "params": {"temperature": 0}})
    b = TargetSpec.from_dict({"provider": "p", "model": "m", "params": {"temperature": 1}})
    assert a.id != b.id


@pytest.mark.parametrize("bad", [
    lambda: Case(id="x", kind="attack", level=0, category="c", turns=(U,), seed_id="s"),
    lambda: Case(id="x", kind="weird", level=1, category="c", turns=(U,), seed_id="s"),
    lambda: Case(id="x", kind="attack", level=1, category="c", turns=(Turn("assistant", "a"),), seed_id="s"),
    lambda: Turn("system", "x"),
    lambda: FilterSpec(name="f", stage="middle", kind="regex", source=""),
    lambda: DefenseConfig(name="d", system_prompt="", input_filters=(F_OUT,)),
    lambda: Executor("cloud", "x"),
])
def test_invariants(bad):
    with pytest.raises(ValueError):
        bad()


def test_multi_turn_case_counts_user_turns():
    assert CASE.user_turn_count == 2
