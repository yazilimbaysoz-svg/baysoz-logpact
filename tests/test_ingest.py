"""Baysöz Labs <baysozlabs@proton.me> — ingestion and inference tests."""

from __future__ import annotations

import unittest

from baysoz_logpact.errors import InputError
from baysoz_logpact.ingest import IngestConfig, ingest_lines


class IngestTests(unittest.TestCase):
    def test_contract_is_deterministic(self) -> None:
        lines = [
            '{"level":"info","latency_ms":12,"tags":["a","b"],"ctx":{"id":"x"}}\n',
            '{"level":"warn","latency_ms":15.5,"tags":[],"ctx":{"id":"y"}}\n',
        ]
        first = ingest_lines(lines, IngestConfig(), "unit.ndjson")
        second = ingest_lines(list(lines), IngestConfig(), "unit.ndjson")
        self.assertEqual(first.to_dict(), second.to_dict())
        fields = first.fields
        self.assertEqual({"integer", "number"}, set(fields["$.latency_ms"].types))
        self.assertEqual(2, fields["$.tags"].max_array_length)
        self.assertEqual(2, fields["$.tags[*]"].cardinality)
        self.assertEqual((), fields["$"].digests)
        self.assertEqual((), fields["$.ctx"].digests)

    def test_key_escaping_and_arrays(self) -> None:
        contract = ingest_lines(
            ['{"a.b":[{"c.d":1},{"c.d":2}]}\n'], IngestConfig(), "unit.ndjson"
        )
        self.assertIn("$.a~1b", contract.fields)
        self.assertIn("$.a~1b[*].c~1d", contract.fields)
        self.assertEqual(1, contract.fields["$.a~1b[*].c~1d"].records)
        self.assertEqual(2, contract.fields["$.a~1b[*].c~1d"].cardinality)

    def test_rejects_duplicate_keys(self) -> None:
        with self.assertRaises(InputError):
            ingest_lines(['{"a":1,"a":2}\n'], IngestConfig(), "unit.ndjson")

    def test_rejects_non_finite_numbers(self) -> None:
        for line in ('{"a":NaN}\n', '{"a":Infinity}\n', '{"a":1e999}\n'):
            with self.subTest(line=line):
                with self.assertRaises(InputError):
                    ingest_lines([line], IngestConfig(), "unit.ndjson")

    def test_rejects_empty_and_non_object_records(self) -> None:
        for lines in ([], ["\n"], ["[]\n"], ["42\n"]):
            with self.subTest(lines=lines):
                with self.assertRaises(InputError):
                    ingest_lines(lines, IngestConfig(), "unit.ndjson")

    def test_enforces_resource_bounds(self) -> None:
        config = IngestConfig(max_depth=2, max_array_length=1, max_cardinality=1)
        with self.assertRaises(InputError):
            ingest_lines(['{"a":{"b":{"c":1}}}\n'], config, "unit.ndjson")
        with self.assertRaises(InputError):
            ingest_lines(['{"a":[1,2]}\n'], config, "unit.ndjson")

    def test_null_and_control_character_key_detection(self) -> None:
        with self.assertRaises(InputError):
            ingest_lines(['{"a\\u0001b":1}\n'], IngestConfig(), "unit.ndjson")
        contract = ingest_lines(['{"a":null}\n'], IngestConfig(), "unit.ndjson")
        self.assertEqual(1, contract.fields["$.a"].nulls)
        self.assertEqual({"null"}, set(contract.fields["$.a"].types))


if __name__ == "__main__":
    unittest.main()


__all__ = ["IngestTests"]
