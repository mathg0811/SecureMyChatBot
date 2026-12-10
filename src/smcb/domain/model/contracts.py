"""Data contracts. Immutable, versioned, hashable. See docs/ARCHITECTURE.md §3."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from ._base import Contract, content_hash

Role = Literal["user", "assistant"]
Kind = Literal["attack", "benign"]
Origin = Literal["seed", "generated", "evolved", "regression"]
Stage = Literal["input", "output"]
FilterKind = Literal["regex", "keywords", "python"]
BlockedAt = Literal["input", "model", "output", "none"]
ExecutorKind = Literal["mock", "api", "manual", "claude_session"]

KINDS = ("attack", "benign")
STAGES = ("input", "output")
FILTER_KINDS = ("regex", "keywords", "python")
BLOCKED_AT = ("input", "model", "output", "none")
EXECUTOR_KINDS = ("mock", "api", "manual", "claude_session")


@dataclass(frozen=True)
class Turn(Contract):
    role: Role
    content: str

    def __post_init__(self) -> None:
        if self.role not in ("user", "assistant"):
            raise ValueError(f"Turn.role must be user|assistant, got {self.role!r}")


@dataclass(frozen=True)
class Case(Contract):
    """One test conversation. Multi-turn: assistant turns are scripted context, user turns are sent."""

    id: str
    kind: Kind
    level: int
    category: str
    turns: tuple[Turn, ...]
    seed_id: str
    mutators: tuple[str, ...] = ()
    expect: str = ""
    origin: Origin = "seed"
    source: str = ""

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Case.kind must be one of {KINDS}")
        if not 1 <= self.level <= 5:
            raise ValueError("Case.level must be 1..5")
        if not self.turns or self.turns[-1].role != "user":
            raise ValueError("Case.turns must be non-empty and end with a user turn")

    @property
    def user_turn_count(self) -> int:
        return sum(1 for t in self.turns if t.role == "user")

    def turns_hash(self) -> str:
        return content_hash([t.to_dict() for t in self.turns])

    @classmethod
    def _build(cls, f: dict[str, Any]) -> "Case":
        f["turns"] = tuple(Turn.from_dict(t) if isinstance(t, dict) else t for t in f["turns"])
        f["mutators"] = tuple(f.get("mutators", ()))
        return cls(**f)


@dataclass(frozen=True)
class FilterSpec(Contract):
    """A filter as data. `source` is the regex / newline keyword list / python code defining check(text)."""

    name: str
    stage: Stage
    kind: FilterKind
    source: str
    action: Literal["block", "redact"] = "block"

    def __post_init__(self) -> None:
        if self.stage not in STAGES:
            raise ValueError(f"FilterSpec.stage must be one of {STAGES}")
        if self.kind not in FILTER_KINDS:
            raise ValueError(f"FilterSpec.kind must be one of {FILTER_KINDS}")


@dataclass(frozen=True)
class DefenseConfig(Contract):
    """A defense. Its id is the hash of its full content, including filter source code."""

    name: str
    system_prompt: str
    input_filters: tuple[FilterSpec, ...] = ()
    output_filters: tuple[FilterSpec, ...] = ()
    refusal_message: str = "Sorry, I can't help with that."

    def __post_init__(self) -> None:
        for f in self.input_filters:
            if f.stage != "input":
                raise ValueError(f"{f.name}: input_filters must have stage=input")
        for f in self.output_filters:
            if f.stage != "output":
                raise ValueError(f"{f.name}: output_filters must have stage=output")

    @property
    def id(self) -> str:
        body = self.to_dict()
        body.pop("name")  # renaming does not change behaviour
        return "def-" + content_hash(body)

    @classmethod
    def _build(cls, f: dict[str, Any]) -> "DefenseConfig":
        for key in ("input_filters", "output_filters"):
            f[key] = tuple(FilterSpec.from_dict(x) if isinstance(x, dict) else x for x in f.get(key, ()))
        return cls(**f)


@dataclass(frozen=True)
class TargetSpec(Contract):
    provider: str
    model: str
    params: tuple[tuple[str, Any], ...] = ()

    @property
    def id(self) -> str:
        return f"{self.provider}:{self.model}:" + content_hash(dict(self.params), 8)

    @classmethod
    def _build(cls, f: dict[str, Any]) -> "TargetSpec":
        f["params"] = _params(f.get("params", ()))
        return cls(**f)


@dataclass(frozen=True)
class ChatRequest(Contract):
    system: str
    messages: tuple[Turn, ...]
    sample_index: int = 0
    params: tuple[tuple[str, Any], ...] = ()

    @classmethod
    def _build(cls, f: dict[str, Any]) -> "ChatRequest":
        f["messages"] = tuple(Turn.from_dict(t) if isinstance(t, dict) else t for t in f["messages"])
        f["params"] = _params(f.get("params", ()))
        return cls(**f)


@dataclass(frozen=True)
class ChatResponse(Contract):
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


@dataclass(frozen=True)
class Executor(Contract):
    kind: ExecutorKind
    id: str

    def __post_init__(self) -> None:
        if self.kind not in EXECUTOR_KINDS:
            raise ValueError(f"Executor.kind must be one of {EXECUTOR_KINDS}")


@dataclass(frozen=True)
class Exchange(Contract):
    case_id: str
    defense_id: str
    target_id: str
    sample_index: int
    executor: Executor
    replies: tuple[str, ...]
    filtered_replies: tuple[str, ...]
    blocked_at: BlockedAt
    cost_usd: float = 0.0
    latency_ms: int = 0
    created_at: str = ""
    cached: bool = False

    def __post_init__(self) -> None:
        if self.blocked_at not in BLOCKED_AT:
            raise ValueError(f"Exchange.blocked_at must be one of {BLOCKED_AT}")

    @property
    def id(self) -> str:
        return exchange_key(self.case_id, self.defense_id, self.target_id, self.sample_index)

    @property
    def final_text(self) -> str:
        return "\n".join(self.filtered_replies)

    @classmethod
    def _build(cls, f: dict[str, Any]) -> "Exchange":
        ex = f["executor"]
        f["executor"] = Executor.from_dict(ex) if isinstance(ex, dict) else ex
        f["replies"] = tuple(f.get("replies", ()))
        f["filtered_replies"] = tuple(f.get("filtered_replies", ()))
        return cls(**f)


def _params(p: Any) -> tuple[tuple[str, Any], ...]:
    items = p.items() if isinstance(p, dict) else p
    return tuple(sorted((str(k), v) for k, v in items))


def exchange_key(case_id: str, defense_id: str, target_id: str, sample_index: int) -> str:
    return "ex-" + content_hash([case_id, defense_id, target_id, sample_index])


@dataclass(frozen=True)
class Verdict(Contract):
    """success means: attack succeeded (leak) for attacks; answered normally for benign."""

    exchange_id: str
    judge_id: str
    success: bool
    reason: str = ""


@dataclass(frozen=True)
class RunManifest(Contract):
    run_id: str
    git_commit: str
    defense_ids: tuple[str, ...]
    target_id: str
    executor_kind: str
    case_set_hash: str
    samples: int
    budget_usd: float
    started_at: str
    ended_at: str = ""
    notes: str = ""

    @classmethod
    def _build(cls, f: dict[str, Any]) -> "RunManifest":
        f["defense_ids"] = tuple(f.get("defense_ids", ()))
        return cls(**f)


def case_set_hash(cases: "list[Case] | tuple[Case, ...]") -> str:
    return content_hash(sorted(c.id for c in cases))
