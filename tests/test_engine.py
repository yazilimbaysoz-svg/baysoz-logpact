"""Baysöz Labs <baysozlabs@proton.me> — deterministic rule-engine tests."""

from __future__ import annotations

import unittest

from baysoz_logpact.engine import Policy, compare_contracts
from baysoz_logpact.errors import PolicyError
from baysoz_logpact.model import Contract, FieldStats


def _field(
    path: str,
    presence: float,
    *,
    types: dict[str, int] | None = None,
    digests: tuple[str, ...] = (),
    cardinality: int = 1,
    nulls: int = 0,
    array_max: int = 0,
) -> FieldStats:
    return FieldStats(
        path=path,
        records=round(presence * 100),
        record_count=100,
        types=types or {"string": 100},
        nulls=nulls,
        digests=digests,
        cardinality=cardinality,
        max_array_length=array_max,
    )


def _contract(fields: dict[str, FieldStats]) -> Contract:
    return Contract(
        profile="test",
        source="unit.ndjson",
        source_sha256="0" * 64,
        record_count=100,
        fields={path: field for path, field in sorted(fields.items())},
    )


class EngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = Policy()

    def test_no_findings_for_identical_contracts(self) -> None:
        contract = _contract({"$.level": _field("$.level", 1.0)})
        self.assertEqual([], compare_contracts(contract, contract, self.policy))

    def test_field_removed_and_added(self) -> None:
        baseline = _contract(
            {
                "$.old": _field("$.old", 1.0),
                "$.optional": _field("$.optional", 0.4),
            }
        )
        candidate = _contract(
            {
                "$.new": _field("$.new", 0.9),
                "$.optional": _field("$.optional", 0.4),
            }
        )
        findings = compare_contracts(baseline, candidate, self.policy)
        by_id = {item.rule_id: item for item in findings}
        self.assertEqual("error", by_id["LP001"].severity)
        self.assertEqual("warning", by_id["LP002"].severity)

    def test_presence_regression(self) -> None:
        baseline = _contract({"$.id": _field("$.id", 1.0)})
        candidate = _contract({"$.id": _field("$.id", 0.8)})
        findings = compare_contracts(baseline, candidate, self.policy)
        self.assertTrue(any(item.rule_id == "LP003" for item in findings))

    def test_type_conflict_and_numeric_widening(self) -> None:
        baseline = _contract(
            {
                "$.integer": _field("$.integer", 1.0, types={"integer": 100}),
                "$.string": _field("$.string", 1.0, types={"string": 100}),
            }
        )
        conflict = _contract(
            {
                "$.integer": _field("$.integer", 1.0, types={"integer": 100}),
                "$.string": _field("$.string", 1.0, types={"integer": 100}),
            }
        )
        findings = compare_contracts(baseline, conflict, self.policy)
        self.assertTrue(any(item.rule_id == "LP004" for item in findings))
        self.assertFalse(
            any(item.rule_id in {"LP007", "LP008", "LP009"} for item in findings)
        )
        widened = _contract(
            {
                "$.integer": _field("$.integer", 1.0, types={"number": 100}),
                "$.string": _field("$.string", 1.0, types={"string": 100}),
            }
        )
        findings = compare_contracts(baseline, widened, self.policy)
        self.assertTrue(any(item.rule_id == "LP005" for item in findings))

    def test_nullability_enum_and_cardinality_rules(self) -> None:
        baseline = _contract(
            {
                "$.level": _field(
                    "$.level", 1.0, digests=("a" * 24, "b" * 24), cardinality=2
                ),
                "$.payload": _field("$.payload", 1.0, cardinality=2),
                "$.request_id": _field("$.request_id", 1.0, cardinality=4),
                "$.tags": _field("$.tags", 1.0, array_max=4),
            }
        )
        candidate = _contract(
            {
                "$.level": _field("$.level", 1.0, digests=("a" * 24,), cardinality=1),
                "$.payload": _field(
                    "$.payload", 1.0, digests=tuple(str(i).zfill(24) for i in range(33)),
                    cardinality=33,
                ),
                "$.request_id": _field("$.request_id", 1.0, cardinality=100),
                "$.tags": _field("$.tags", 1.0, array_max=100),
                "$.optional": _field("$.optional", 0.1),
            }
        )
        findings = compare_contracts(baseline, candidate, self.policy)
        rule_ids = {item.rule_id for item in findings}
        self.assertIn("LP008", rule_ids)
        self.assertIn("LP009", rule_ids)
        self.assertIn("LP010", rule_ids)
        self.assertIn("LP011", rule_ids)

    def test_growth_and_enum_addition(self) -> None:
        baseline = _contract(
            {
                "$.level": _field(
                    "$.level", 1.0, digests=("a" * 24, "b" * 24), cardinality=2
                )
            }
        )
        candidate = _contract(
            {
                "$.level": _field(
                    "$.level",
                    1.0,
                    digests=("a" * 24, "b" * 24, "c" * 24),
                    cardinality=3,
                )
            }
        )
        findings = compare_contracts(baseline, candidate, self.policy)
        self.assertTrue(any(item.rule_id == "LP007" for item in findings))
        self.assertFalse(any(item.rule_id == "LP010" for item in findings))

    def test_policy_required_and_forbidden_paths(self) -> None:
        contract = _contract({"$.trace_id": _field("$.trace_id", 1.0)})
        policy = Policy(required_paths=("$.span_id",), forbidden_paths=("$.trace_id",))
        findings = compare_contracts(contract, contract, policy)
        rule_ids = {item.rule_id for item in findings}
        self.assertIn("LP012", rule_ids)
        self.assertIn("LP013", rule_ids)

    def test_policy_validation(self) -> None:
        with self.assertRaises(PolicyError):
            Policy(required_presence=2.0).validate()
        with self.assertRaises(PolicyError):
            Policy.from_dict({"unexpected": 1})


if __name__ == "__main__":
    unittest.main()


__all__ = ["EngineTests"]
