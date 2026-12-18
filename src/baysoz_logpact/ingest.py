"""Baysöz Labs <baysozlabs@proton.me> — bounded NDJSON ingestion and inference."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

from .errors import InputError
from .model import Contract, FieldStats

_ATTRIBUTION = "Baysöz Labs <baysozlabs@proton.me>"


@dataclass(frozen=True)
class IngestConfig:
    """Hard resource bounds applied to every ingested record."""

    max_file_bytes: int = 64 * 1024 * 1024
    max_line_bytes: int = 2 * 1024 * 1024
    max_records: int = 250_000
    max_depth: int = 48
    max_keys_per_record: int = 8_192
    max_array_length: int = 8_192
    max_key_chars: int = 256
    max_path_chars: int = 4_096
    max_string_chars: int = 1_048_576
    max_cardinality: int = 4_096
    max_digests: int = 32

    def validate(self) -> None:
        for name in (
            "max_file_bytes",
            "max_line_bytes",
            "max_records",
            "max_depth",
            "max_keys_per_record",
            "max_array_length",
            "max_key_chars",
            "max_path_chars",
            "max_string_chars",
            "max_cardinality",
            "max_digests",
        ):
            value = getattr(self, name)
            if value < 1:
                msg = f"{name} must be at least 1"
                raise InputError(msg)
        if self.max_digests > self.max_cardinality:
            msg = "max_digests cannot exceed max_cardinality"
            raise InputError(msg)

    def to_dict(self) -> dict[str, int]:
        return {
            "max_file_bytes": self.max_file_bytes,
            "max_line_bytes": self.max_line_bytes,
            "max_records": self.max_records,
            "max_depth": self.max_depth,
            "max_keys_per_record": self.max_keys_per_record,
            "max_array_length": self.max_array_length,
            "max_key_chars": self.max_key_chars,
            "max_path_chars": self.max_path_chars,
            "max_string_chars": self.max_string_chars,
            "max_cardinality": self.max_cardinality,
            "max_digests": self.max_digests,
        }


@dataclass(slots=True)
class _Accumulator:
    path: str
    record_count: int
    records: int = 0
    types: dict[str, int] = field(default_factory=dict)
    nulls: int = 0
    digests: set[str] = field(default_factory=set)
    cardinality: int = 0
    cardinality_exact: bool = True
    max_array_length: int = 0

    def observe(
        self,
        type_name: str,
        digest: str | None,
        array_length: int,
        seen_paths: set[str],
        seen_types: set[tuple[str, str]],
        config: IngestConfig,
    ) -> None:
        if self.path not in seen_paths:
            seen_paths.add(self.path)
            self.records += 1
        pair = (self.path, type_name)
        if pair not in seen_types:
            seen_types.add(pair)
            self.types[type_name] = self.types.get(type_name, 0) + 1
            if type_name == "null":
                self.nulls += 1
        if array_length > self.max_array_length:
            self.max_array_length = array_length
        if digest is None or digest in self.digests:
            return
        if len(self.digests) >= config.max_cardinality:
            self.cardinality_exact = False
            self.cardinality = config.max_cardinality + 1
            return
        self.digests.add(digest)
        if self.cardinality_exact:
            self.cardinality = len(self.digests)

    def to_stats(self, max_digests: int) -> FieldStats:
        sample = sorted(self.digests)[:max_digests]
        return FieldStats(
            path=self.path,
            records=self.records,
            record_count=self.record_count,
            types=dict(sorted(self.types.items())),
            nulls=self.nulls,
            digests=tuple(sample),
            cardinality=self.cardinality,
            cardinality_exact=self.cardinality_exact,
            max_array_length=self.max_array_length,
        )


@dataclass(slots=True)
class _WalkState:
    config: IngestConfig
    accumulators: dict[str, _Accumulator]
    seen_paths: set[str] = field(default_factory=set)
    seen_types: set[tuple[str, str]] = field(default_factory=set)
    keys: int = 0


def _escape_key(key: str) -> str:
    return (
        key.replace("~", "~0")
        .replace(".", "~1")
        .replace("[", "~2")
        .replace("]", "~3")
    )


def _join_path(prefix: str, key: str) -> str:
    escaped = _escape_key(key)
    return escaped if not prefix else f"{prefix}.{escaped}"


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    msg = "unsupported JSON value"
    raise InputError(msg)


def _scalar_digest(value: Any, type_name: str) -> str | None:
    if type_name == "null":
        return None
    if type_name == "number":
        if not math.isfinite(value):
            msg = "non-finite number is not permitted"
            raise InputError(msg)
        normalized: Any = repr(value)
    elif type_name == "integer":
        normalized = str(value)
    else:
        normalized = value
    payload = json.dumps(
        [type_name, normalized],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.blake2b(payload.encode("utf-8"), digest_size=12).hexdigest()


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            msg = f"duplicate JSON key {key!r}"
            raise ValueError(msg)
        result[key] = value
    return result


def _reject_constant(token: str) -> Any:
    msg = f"non-finite JSON constant {token!r}"
    raise ValueError(msg)


def _finite_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        msg = "non-finite number is not permitted"
        raise ValueError(msg)
    return value


def _observe_value(value: Any, path: str, depth: int, state: _WalkState) -> None:
    config = state.config
    if depth > config.max_depth:
        msg = f"record depth exceeds {config.max_depth}"
        raise InputError(msg)
    if len(path) > config.max_path_chars:
        msg = f"field path exceeds {config.max_path_chars} characters"
        raise InputError(msg)
    name = _type_name(value)
    digest = (
        _scalar_digest(value, name)
        if name in {"boolean", "integer", "number", "string"}
        else None
    )
    array_length = len(value) if name == "array" else 0
    accumulator = state.accumulators.get(path)
    if accumulator is None:
        accumulator = _Accumulator(path=path, record_count=0)
        state.accumulators[path] = accumulator
    accumulator.observe(
        name,
        digest,
        array_length,
        state.seen_paths,
        state.seen_types,
        config,
    )
    if name == "object":
        state.keys += len(value)
        if state.keys > config.max_keys_per_record:
            msg = f"record exceeds {config.max_keys_per_record} keys"
            raise InputError(msg)
        for key, child in value.items():
            if not isinstance(key, str) or not key:
                msg = "object keys must be non-empty strings"
                raise InputError(msg)
            if len(key) > config.max_key_chars:
                msg = f"object key exceeds {config.max_key_chars} characters"
                raise InputError(msg)
            if any(ord(char) < 32 for char in key):
                msg = "object keys must not contain control characters"
                raise InputError(msg)
            child_path = _join_path(path, key)
            _observe_value(child, child_path, depth + 1, state)
        return
    if name == "array":
        if len(value) > config.max_array_length:
            msg = f"array exceeds {config.max_array_length} elements"
            raise InputError(msg)
        child_path = f"{path}[*]"
        for child in value:
            _observe_value(child, child_path, depth + 1, state)
        return
    if name == "string" and len(value) > config.max_string_chars:
        msg = f"string exceeds {config.max_string_chars} characters"
        raise InputError(msg)


def _parse_line(raw_line: str, line_number: int, config: IngestConfig) -> dict[str, Any]:
    encoded = raw_line.encode("utf-8")
    if len(encoded) > config.max_line_bytes:
        msg = f"line {line_number} exceeds {config.max_line_bytes} bytes"
        raise InputError(msg)
    try:
        value = json.loads(
            raw_line,
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
    except ValueError as exc:
        msg = f"line {line_number} is not strict JSON: {exc}"
        raise InputError(msg) from exc
    if not isinstance(value, dict):
        msg = f"line {line_number} must contain a JSON object"
        raise InputError(msg)
    return value


def ingest_lines(
    lines: Iterable[str],
    config: IngestConfig,
    source: str,
) -> Contract:
    """Infer a deterministic contract from strict NDJSON lines."""

    config.validate()
    digest = hashlib.sha256()
    accumulators: dict[str, _Accumulator] = {}
    record_count = 0
    for line_number, raw_line in enumerate(lines, start=1):
        digest.update(raw_line.encode("utf-8"))
        if record_count >= config.max_records:
            msg = f"input exceeds {config.max_records} records"
            raise InputError(msg)
        if not raw_line.strip():
            msg = f"line {line_number} is empty"
            raise InputError(msg)
        record = _parse_line(raw_line, line_number, config)
        record_count += 1
        state = _WalkState(config=config, accumulators=accumulators)
        try:
            _observe_value(record, "$", 0, state)
        except InputError as exc:
            msg = f"line {line_number}: {exc}"
            raise InputError(msg) from exc
    if record_count == 0:
        msg = "input contains no records"
        raise InputError(msg)
    for accumulator in accumulators.values():
        accumulator.record_count = record_count
    fields = {
        path: accumulator.to_stats(config.max_digests)
        for path, accumulator in sorted(accumulators.items())
    }
    return Contract(
        profile="auto",
        source=source,
        source_sha256=digest.hexdigest(),
        record_count=record_count,
        fields=fields,
        limits=config.to_dict(),
    )


def ingest_stream(handle: TextIO, config: IngestConfig, source: str) -> Contract:
    """Infer a contract from an already-open UTF-8 stream."""

    try:
        return ingest_lines(handle, config, source)
    except UnicodeError as exc:
        msg = f"{source} is not valid UTF-8: {exc}"
        raise InputError(msg) from exc


def ingest_file(path: str | Path, config: IngestConfig) -> Contract:
    """Infer a contract from a bounded NDJSON file."""

    target = Path(path)
    if not target.is_file():
        msg = f"input is not a regular file: {target}"
        raise InputError(msg)
    byte_count = target.stat().st_size
    if byte_count > config.max_file_bytes:
        msg = f"input exceeds {config.max_file_bytes} bytes"
        raise InputError(msg)
    with target.open("r", encoding="utf-8-sig", errors="strict") as handle:
        return ingest_stream(handle, config, str(target))


def ingest_source(source: str, config: IngestConfig) -> Contract:
    """Infer a contract from a path or standard input."""

    if source == "-":
        return ingest_stream(sys.stdin, config, "stdin")
    return ingest_file(source, config)


__all__ = [
    "IngestConfig",
    "ingest_file",
    "ingest_lines",
    "ingest_source",
    "ingest_stream",
]
