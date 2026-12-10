"""Shared mechanics for contracts: canonical JSON, content hashing, dict round-trip."""
from __future__ import annotations

import dataclasses
import hashlib
import json
from typing import Any, Mapping, TypeVar

T = TypeVar("T", bound="Contract")


def canonical_json(value: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace, UTF-8 preserved."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(value: Any, length: int = 16) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()[:length]


def _to_plain(value: Any) -> Any:
    if isinstance(value, Contract):
        return value.to_dict()
    if isinstance(value, (list, tuple)):
        return [_to_plain(v) for v in value]
    if isinstance(value, Mapping):
        return {k: _to_plain(v) for k, v in value.items()}
    return value


class Contract:
    """Mixin for frozen dataclasses that are part of the data contract."""

    SCHEMA_VERSION: int = 1

    def to_dict(self) -> dict[str, Any]:
        out = {f.name: _to_plain(getattr(self, f.name)) for f in dataclasses.fields(self)}  # type: ignore[arg-type]
        out["schema_version"] = self.SCHEMA_VERSION
        return out

    @classmethod
    def from_dict(cls: type[T], data: Mapping[str, Any]) -> T:
        version = data.get("schema_version", cls.SCHEMA_VERSION)
        if version != cls.SCHEMA_VERSION:
            raise ValueError(f"{cls.__name__}: unsupported schema_version {version}")
        names = {f.name for f in dataclasses.fields(cls)}  # type: ignore[arg-type]
        return cls._build({k: v for k, v in data.items() if k in names})

    @classmethod
    def _build(cls: type[T], fields: dict[str, Any]) -> T:
        """Override to rebuild nested contracts and tuples."""
        return cls(**fields)
