"""Baysöz Labs <baysozlabs@proton.me> — immutable contract and finding models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import ATTRIBUTION, SCHEMA_VERSION, TOOL_NAME, VERSION
from .errors import ContractError

SEVERITIES = ("error", "warning", "info")
FIELD_TYPES = ("null", "boolean", "integer", "number", "string", "array", "object")


@dataclass(frozen=True, slots=True)
class FieldStats:
    """Aggregated evidence for one canonical log path.

    Attribution: Baysöz Labs <baysozlabs@proton.me>.
    """

    path: str
    records: int
    record_count: int
    types: dict[str, int] = field(default_factory=dict)
    nulls: int = 0
    digests: tuple[str, ...] = ()
    cardinality: int = 0
    cardinality_exact: bool = True
    max_array_length: int = 0

    @property
    def presence(self) -> float:
        if self.record_count == 0:
            return 0.0
        return round(self.records / self.record_count, 6)

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "records": self.records,
            "record_count": self.record_count,
            "presence": self.presence,
            "types": dict(sorted(self.types.items())),
            "nulls": self.nulls,
            "value_digests": list(self.digests),
            "cardinality": self.cardinality,
            "cardinality_exact": self.cardinality_exact,
            "max_array_length": self.max_array_length,
        }

    @classmethod
    def from_dict(cls, value: Any) -> FieldStats:
        if not isinstance(value, dict):
            msg = "each fields entry must be an object"
            raise ContractError(msg)
        try:
            path = value["path"]
            records = value["records"]
            record_count = value["record_count"]
        except KeyError as exc:
            msg = f"field entry missing {exc.args[0]!r}"
            raise ContractError(msg) from exc
        if not isinstance(path, str) or not path:
            msg = "field path must be a non-empty string"
            raise ContractError(msg)
        if not isinstance(records, int) or isinstance(records, bool) or records < 0:
            msg = "field records must be a non-negative integer"
            raise ContractError(msg)
        if (
            not isinstance(record_count, int)
            or isinstance(record_count, bool)
            or record_count < 1
        ):
            msg = "field record_count must be a positive integer"
            raise ContractError(msg)
        raw_types = value.get("types", {})
        if not isinstance(raw_types, dict):
            msg = "field types must be an object"
            raise ContractError(msg)
        types: dict[str, int] = {}
        for name, count in raw_types.items():
            if name not in FIELD_TYPES:
                msg = f"unknown field type {name!r}"
                raise ContractError(msg)
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                msg = "field type counts must be non-negative integers"
                raise ContractError(msg)
            types[name] = count
        raw_digests = value.get("value_digests", [])
        if not isinstance(raw_digests, list) or not all(
            isinstance(item, str) and len(item) == 24 for item in raw_digests
        ):
            msg = "value_digests must contain 24-character strings"
            raise ContractError(msg)
        raw_nulls = value.get("nulls", 0)
        raw_cardinality = value.get("cardinality", 0)
        raw_exact = value.get("cardinality_exact", True)
        raw_array = value.get("max_array_length", 0)
        for label, item in (
            ("nulls", raw_nulls),
            ("cardinality", raw_cardinality),
            ("max_array_length", raw_array),
        ):
            if not isinstance(item, int) or isinstance(item, bool) or item < 0:
                msg = f"field {label} must be a non-negative integer"
                raise ContractError(msg)
        if not isinstance(raw_exact, bool):
            msg = "cardinality_exact must be a boolean"
            raise ContractError(msg)
        return cls(
            path=path,
            records=records,
            record_count=record_count,
            types=types,
            nulls=raw_nulls,
            digests=tuple(sorted(set(raw_digests))),
            cardinality=raw_cardinality,
            cardinality_exact=raw_exact,
            max_array_length=raw_array,
        )


@dataclass(frozen=True, slots=True)
class Contract:
    """Deterministic structured-log contract.

    Attribution: Baysöz Labs <baysozlabs@proton.me>.
    """

    profile: str
    source: str
    source_sha256: str
    record_count: int
    fields: dict[str, FieldStats]
    source_type: str = "ndjson"
    limits: dict[str, int] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION
    generator: str = ATTRIBUTION
    tool: str = TOOL_NAME
    tool_version: str = VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "attribution": self.generator,
            "schema_version": self.schema_version,
            "tool": self.tool,
            "tool_version": self.tool_version,
            "profile": self.profile,
            "source": self.source,
            "source_type": self.source_type,
            "source_sha256": self.source_sha256,
            "record_count": self.record_count,
            "field_count": len(self.fields),
            "limits": dict(sorted(self.limits.items())),
            "fields": {
                path: stats.to_dict() for path, stats in sorted(self.fields.items())
            },
        }

    @classmethod
    def from_dict(cls, value: Any) -> Contract:
        if not isinstance(value, dict):
            msg = "contract must be a JSON object"
            raise ContractError(msg)
        if value.get("attribution") != ATTRIBUTION:
            msg = f"contract attribution must be {ATTRIBUTION!r}"
            raise ContractError(msg)
        if value.get("schema_version") != SCHEMA_VERSION:
            msg = f"unsupported contract schema_version: {value.get('schema_version')!r}"
            raise ContractError(msg)
        raw_fields = value.get("fields")
        if not isinstance(raw_fields, dict):
            msg = "contract fields must be an object"
            raise ContractError(msg)
        fields: dict[str, FieldStats] = {}
        for path, item in raw_fields.items():
            if not isinstance(path, str) or not path:
                msg = "contract field keys must be non-empty strings"
                raise ContractError(msg)
            stats = FieldStats.from_dict(item)
            if stats.path != path:
                msg = "contract field key and path disagree"
                raise ContractError(msg)
            fields[path] = stats
        record_count = value.get("record_count")
        if (
            not isinstance(record_count, int)
            or isinstance(record_count, bool)
            or record_count < 1
        ):
            msg = "contract record_count must be a positive integer"
            raise ContractError(msg)
        for stats in fields.values():
            if stats.record_count != record_count:
                msg = "field record_count must equal contract record_count"
                raise ContractError(msg)
        raw_limits = value.get("limits", {})
        if not isinstance(raw_limits, dict) or not all(
            isinstance(key, str)
            and isinstance(item, int)
            and not isinstance(item, bool)
            and item >= 0
            for key, item in raw_limits.items()
        ):
            msg = "contract limits must map strings to non-negative integers"
            raise ContractError(msg)
        return cls(
            profile=_require_string(value, "profile"),
            source=_require_string(value, "source"),
            source_sha256=_require_string(value, "source_sha256"),
            record_count=record_count,
            fields=fields,
            source_type=value.get("source_type", "ndjson"),
            limits=dict(sorted(raw_limits.items())),
        )


@dataclass(frozen=True, slots=True)
class Finding:
    """A deterministic, evidence-backed oracle finding."""

    rule_id: str
    severity: str
    path: str
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            msg = f"unknown severity {self.severity!r}"
            raise ValueError(msg)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
            "evidence": dict(sorted(self.evidence.items())),
        }


def _require_string(value: dict[str, Any], key: str) -> str:
    item = value.get(key)
    if not isinstance(item, str) or not item:
        msg = f"contract {key} must be a non-empty string"
        raise ContractError(msg)
    return item


__all__ = ["Contract", "FieldStats", "Finding", "SEVERITIES", "FIELD_TYPES"]
