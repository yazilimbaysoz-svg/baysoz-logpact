"""Baysöz Labs <baysozlabs@proton.me> — deterministic drift rule engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .errors import PolicyError
from .model import Contract, FieldStats, Finding

_ATTRIBUTION = "Baysöz Labs <baysozlabs@proton.me>"


@dataclass(frozen=True, slots=True)
class Rule:
    """Rule metadata used by text, JSON, and SARIF renderers."""

    rule_id: str
    title: str
    description: str
    default_level: str


RULES: tuple[Rule, ...] = (
    Rule(
        "LP001",
        "FieldRemoved",
        "A field present in the baseline is absent from the candidate.",
        "error",
    ),
    Rule(
        "LP002",
        "FieldAdded",
        "A materially present field is absent from the baseline contract.",
        "warning",
    ),
    Rule(
        "LP003",
        "PresenceRegression",
        "A normally present field disappeared from a material share of records.",
        "error",
    ),
    Rule(
        "LP004",
        "TypeConflict",
        "A path changed to an incompatible JSON type domain.",
        "error",
    ),
    Rule(
        "LP005",
        "NumericWidening",
        "An integer path widened to a floating-point number domain.",
        "warning",
    ),
    Rule(
        "LP006",
        "NullabilityChange",
        "A path materially increased its observed null ratio.",
        "warning",
    ),
    Rule(
        "LP007",
        "EnumGrowth",
        "An exact bounded value set gained an unseen value digest.",
        "warning",
    ),
    Rule(
        "LP008",
        "EnumShrink",
        "An exact bounded value set lost a previously observed value digest.",
        "warning",
    ),
    Rule(
        "LP009",
        "EnumUnbounded",
        "A previously bounded value set became too large to certify.",
        "warning",
    ),
    Rule(
        "LP010",
        "CardinalityExplosion",
        "A path exceeded configured or baseline-relative cardinality bounds.",
        "error",
    ),
    Rule(
        "LP011",
        "ArrayGrowth",
        "An array path exceeded baseline-relative length bounds.",
        "warning",
    ),
    Rule(
        "LP012",
        "RequiredPathMissing",
        "A path required by policy is missing from the candidate.",
        "error",
    ),
    Rule(
        "LP013",
        "ForbiddenPathPresent",
        "A path forbidden by policy is present in the candidate.",
        "error",
    ),
)

_RULE_BY_ID = {rule.rule_id: rule for rule in RULES}


@dataclass(frozen=True, slots=True)
class Policy:
    """Machine-checkable acceptance policy for log contract drift."""

    required_presence: float = 0.95
    presence_drop: float = 0.05
    min_new_field_presence: float = 0.05
    null_growth: float = 0.05
    max_enum_values: int = 32
    cardinality_growth_factor: float = 3.0
    cardinality_min_delta: int = 25
    array_growth_factor: float = 2.0
    array_min_delta: int = 10
    allow_numeric_widening: bool = True
    required_paths: tuple[str, ...] = ()
    forbidden_paths: tuple[str, ...] = ()
    cardinality_limits: dict[str, int] = field(default_factory=dict)
    attribution: str = _ATTRIBUTION

    def validate(self) -> None:
        for name in (
            "required_presence",
            "presence_drop",
            "min_new_field_presence",
            "null_growth",
        ):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                msg = f"{name} must be between 0 and 1"
                raise PolicyError(msg)
        for name in (
            "cardinality_growth_factor",
            "array_growth_factor",
        ):
            if getattr(self, name) < 1.0:
                msg = f"{name} must be at least 1"
                raise PolicyError(msg)
        if self.max_enum_values < 1:
            msg = "max_enum_values must be at least 1"
            raise PolicyError(msg)
        if self.cardinality_min_delta < 0 or self.array_min_delta < 0:
            msg = "minimum deltas must be non-negative"
            raise PolicyError(msg)
        for path, limit in self.cardinality_limits.items():
            if not isinstance(path, str) or not path:
                msg = "cardinality_limits keys must be non-empty strings"
                raise PolicyError(msg)
            if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
                msg = "cardinality_limits values must be positive integers"
                raise PolicyError(msg)

    def to_dict(self) -> dict[str, Any]:
        return {
            "attribution": self.attribution,
            "required_presence": self.required_presence,
            "presence_drop": self.presence_drop,
            "min_new_field_presence": self.min_new_field_presence,
            "null_growth": self.null_growth,
            "max_enum_values": self.max_enum_values,
            "cardinality_growth_factor": self.cardinality_growth_factor,
            "cardinality_min_delta": self.cardinality_min_delta,
            "array_growth_factor": self.array_growth_factor,
            "array_min_delta": self.array_min_delta,
            "allow_numeric_widening": self.allow_numeric_widening,
            "required_paths": list(self.required_paths),
            "forbidden_paths": list(self.forbidden_paths),
            "cardinality_limits": dict(sorted(self.cardinality_limits.items())),
        }

    @classmethod
    def from_dict(cls, value: Any) -> Policy:
        if not isinstance(value, dict):
            msg = "policy must be a JSON object"
            raise PolicyError(msg)
        if value.get("attribution", _ATTRIBUTION) != _ATTRIBUTION:
            msg = f"policy attribution must be {_ATTRIBUTION!r} when supplied"
            raise PolicyError(msg)
        raw_paths = value.get("required_paths", [])
        forbidden = value.get("forbidden_paths", [])
        limits = value.get("cardinality_limits", {})
        if not _string_list(raw_paths) or not _string_list(forbidden):
            msg = "required_paths and forbidden_paths must be string arrays"
            raise PolicyError(msg)
        if not isinstance(limits, dict):
            msg = "cardinality_limits must be an object"
            raise PolicyError(msg)
        known = set(cls.__dataclass_fields__)
        unknown = sorted(set(value) - known)
        if unknown:
            msg = f"unknown policy keys: {', '.join(unknown)}"
            raise PolicyError(msg)
        policy = cls(
            required_presence=_number(value, "required_presence", float, 0.95),
            presence_drop=_number(value, "presence_drop", float, 0.05),
            min_new_field_presence=_number(
                value, "min_new_field_presence", float, 0.05
            ),
            null_growth=_number(value, "null_growth", float, 0.05),
            max_enum_values=_number(value, "max_enum_values", int, 32),
            cardinality_growth_factor=_number(
                value, "cardinality_growth_factor", float, 3.0
            ),
            cardinality_min_delta=_number(value, "cardinality_min_delta", int, 25),
            array_growth_factor=_number(value, "array_growth_factor", float, 2.0),
            array_min_delta=_number(value, "array_min_delta", int, 10),
            allow_numeric_widening=_bool(value, "allow_numeric_widening", True),
            required_paths=tuple(sorted(set(raw_paths))),
            forbidden_paths=tuple(sorted(set(forbidden))),
            cardinality_limits=dict(limits),
        )
        policy.validate()
        return policy


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(
        isinstance(item, str) and item for item in value
    )


def _number(
    value: dict[str, Any], key: str, kind: type, default: int | float
) -> int | float:
    item = value.get(key, default)
    if isinstance(item, bool) or not isinstance(item, kind):
        msg = f"policy {key} must be a {kind.__name__}"
        raise PolicyError(msg)
    return item


def _bool(value: dict[str, Any], key: str, default: bool) -> bool:
    item = value.get(key, default)
    if not isinstance(item, bool):
        msg = f"policy {key} must be a boolean"
        raise PolicyError(msg)
    return item


def _finding(
    rule_id: str,
    path: str,
    message: str,
    severity: str | None = None,
    **evidence: Any,
) -> Finding:
    rule = _RULE_BY_ID[rule_id]
    return Finding(
        rule_id=rule_id,
        severity=severity or rule.default_level,
        path=path,
        message=message,
        evidence=evidence,
    )


def _scalar_types(stats: FieldStats) -> set[str]:
    return {name for name in stats.types if name not in {"null", "array", "object"}}


def _null_ratio(stats: FieldStats) -> float:
    if stats.records == 0:
        return 0.0
    return stats.nulls / stats.records


def _enum_findings(
    path: str,
    baseline: FieldStats,
    candidate: FieldStats,
    policy: Policy,
    findings: list[Finding],
) -> None:
    if not baseline.cardinality_exact or baseline.cardinality > policy.max_enum_values:
        return
    if not candidate.cardinality_exact:
        findings.append(
            _finding(
                "LP009",
                path,
                "bounded value set is no longer exact",
                cardinality=candidate.cardinality,
                baseline_cardinality=baseline.cardinality,
            )
        )
        return
    if candidate.cardinality > policy.max_enum_values:
        findings.append(
            _finding(
                "LP009",
                path,
                "bounded value set exceeded the configured enumeration limit",
                cardinality=candidate.cardinality,
                limit=policy.max_enum_values,
            )
        )
        return
    baseline_values = set(baseline.digests)
    if not baseline_values:
        return
    candidate_values = set(candidate.digests)
    added = sorted(candidate_values - baseline_values)
    removed = sorted(baseline_values - candidate_values)
    if added:
        findings.append(
            _finding(
                "LP007",
                path,
                f"value set gained {len(added)} unseen digest(s)",
                added_digests=added,
                baseline_cardinality=baseline.cardinality,
                candidate_cardinality=candidate.cardinality,
            )
        )
    if removed:
        findings.append(
            _finding(
                "LP008",
                path,
                f"value set lost {len(removed)} previously seen digest(s)",
                removed_digests=removed,
                baseline_cardinality=baseline.cardinality,
                candidate_cardinality=candidate.cardinality,
            )
        )


def _cardinality_finding(
    path: str,
    baseline: FieldStats,
    candidate: FieldStats,
    policy: Policy,
) -> Finding | None:
    configured_limit = policy.cardinality_limits.get(path)
    if configured_limit is not None and candidate.cardinality > configured_limit:
        return _finding(
            "LP010",
            path,
            "cardinality exceeded the configured policy limit",
            cardinality=candidate.cardinality,
            limit=configured_limit,
        )
    threshold = int(
        baseline.cardinality * policy.cardinality_growth_factor
        + policy.cardinality_min_delta
    )
    if baseline.cardinality >= 1 and candidate.cardinality > threshold:
        return _finding(
            "LP010",
            path,
            "cardinality grew beyond the baseline-relative threshold",
            cardinality=candidate.cardinality,
            baseline_cardinality=baseline.cardinality,
            threshold=threshold,
        )
    return None


def compare_contracts(
    baseline: Contract,
    candidate: Contract,
    policy: Policy | None = None,
) -> list[Finding]:
    """Compare two inferred contracts without executing candidate inputs."""

    active = policy or Policy()
    active.validate()
    findings: list[Finding] = []
    baseline_paths = set(baseline.fields)
    candidate_paths = set(candidate.fields)

    for path in sorted(baseline_paths - candidate_paths):
        stats = baseline.fields[path]
        severity = "error" if stats.presence >= active.required_presence else "warning"
        findings.append(
            _finding(
                "LP001",
                path,
                "field is absent from the candidate contract",
                severity=severity,
                baseline_presence=stats.presence,
            )
        )

    for path in sorted(candidate_paths - baseline_paths):
        stats = candidate.fields[path]
        if stats.presence >= active.min_new_field_presence:
            findings.append(
                _finding(
                    "LP002",
                    path,
                    "field was not declared in the baseline contract",
                    candidate_presence=stats.presence,
                    cardinality=stats.cardinality,
                )
            )

    potential_required = baseline_paths & candidate_paths
    for path in sorted(potential_required):
        base = baseline.fields[path]
        next_stats = candidate.fields[path]
        delta = round(base.presence - next_stats.presence, 6)
        if base.presence >= active.required_presence and delta >= active.presence_drop:
            severity = "error" if delta >= 0.5 else "warning"
            findings.append(
                _finding(
                    "LP003",
                    path,
                    "field presence regressed materially",
                    severity=severity,
                    baseline_presence=base.presence,
                    candidate_presence=next_stats.presence,
                    drop=delta,
                )
            )

        base_types = set(base.types)
        next_types = set(next_stats.types)
        base_scalars = _scalar_types(base)
        next_scalars = _scalar_types(next_stats)
        type_domain_changed = False
        if base_scalars and next_scalars:
            widening = (
                active.allow_numeric_widening
                and base_scalars == {"integer"}
                and next_scalars == {"number"}
            )
            if widening:
                type_domain_changed = True
                findings.append(
                    _finding(
                        "LP005",
                        path,
                        "integer domain widened to number",
                        baseline_types=sorted(base_scalars),
                        candidate_types=sorted(next_scalars),
                    )
                )
            elif base_scalars.isdisjoint(next_scalars):
                type_domain_changed = True
                findings.append(
                    _finding(
                        "LP004",
                        path,
                        "scalar type domain changed incompatibly",
                        baseline_types=sorted(base_scalars),
                        candidate_types=sorted(next_scalars),
                    )
                )
        structural_change = bool(
            ({"array", "object"} & base_types) != ({"array", "object"} & next_types)
        )
        if structural_change:
            type_domain_changed = True
            findings.append(
                _finding(
                    "LP004",
                    path,
                    "structural JSON type domain changed incompatibly",
                    baseline_types=sorted(base_types),
                    candidate_types=sorted(next_types),
                )
            )

        null_delta = round(_null_ratio(next_stats) - _null_ratio(base), 6)
        if null_delta >= active.null_growth and next_stats.nulls > 0:
            findings.append(
                _finding(
                    "LP006",
                    path,
                    "null ratio increased materially",
                    baseline_nulls=base.nulls,
                    candidate_nulls=next_stats.nulls,
                    delta=null_delta,
                )
            )

        if not type_domain_changed:
            _enum_findings(path, base, next_stats, active, findings)
        cardinality = _cardinality_finding(path, base, next_stats, active)
        if cardinality is not None:
            findings.append(cardinality)

        if base.max_array_length > 0 and next_stats.max_array_length > 0:
            array_threshold = int(
                base.max_array_length * active.array_growth_factor
                + active.array_min_delta
            )
            if next_stats.max_array_length > array_threshold:
                findings.append(
                    _finding(
                        "LP011",
                        path,
                        "maximum observed array length grew materially",
                        baseline_max=base.max_array_length,
                        candidate_max=next_stats.max_array_length,
                        threshold=array_threshold,
                    )
                )

    for path in active.required_paths:
        stats = candidate.fields.get(path)
        if stats is None or stats.presence < active.required_presence:
            findings.append(
                _finding(
                    "LP012",
                    path,
                    "path required by policy does not meet presence threshold",
                    candidate_presence=stats.presence if stats is not None else 0.0,
                    required_presence=active.required_presence,
                )
            )

    for path in active.forbidden_paths:
        stats = candidate.fields.get(path)
        if stats is not None and stats.records > 0:
            findings.append(
                _finding(
                    "LP013",
                    path,
                    "path forbidden by policy is present",
                    candidate_presence=stats.presence,
                    records=stats.records,
                )
            )

    return sorted(
        findings,
        key=lambda item: (item.rule_id, item.path, item.message),
    )


__all__ = ["RULES", "Policy", "compare_contracts"]
