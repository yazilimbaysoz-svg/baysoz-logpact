"""Baysöz Labs <baysozlabs@proton.me> — CLI and report tests."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from baysoz_logpact import ATTRIBUTION, TOOL_NAME, VERSION
from baysoz_logpact.cli import main

TEST_ATTRIBUTION = f"Attribution: {ATTRIBUTION}"


class CliAttributionTests(unittest.TestCase):
    def test_version_contains_attribution(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as context:
                main(["--version"])
        self.assertEqual(0, context.exception.code)
        self.assertIn(ATTRIBUTION, stdout.getvalue())
        self.assertIn(VERSION, stdout.getvalue())

    def test_root_help_contains_attribution(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as context:
                main(["--help"])
        self.assertEqual(0, context.exception.code)
        self.assertIn(TEST_ATTRIBUTION, stdout.getvalue())

    def test_subcommand_help_contains_attribution(self) -> None:
        for command in ("capture", "check", "diff", "rules"):
            with self.subTest(command=command):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    with self.assertRaises(SystemExit) as context:
                        main([command, "--help"])
                self.assertEqual(0, context.exception.code)
                self.assertIn(ATTRIBUTION, stdout.getvalue())


class CliWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.baseline_log = self.root / "baseline.ndjson"
        self.candidate_log = self.root / "candidate.ndjson"
        self.baseline_contract = self.root / "baseline.json"
        self.report = self.root / "report.json"
        self.baseline_log.write_text(
            "\n".join(
                [
                    '{"ts":"2026-01-01T00:00:00Z","level":"info","count":1,'
                    '"tags":["api"],"ctx":{"request_id":"r1"}}',
                    '{"ts":"2026-01-01T00:00:01Z","level":"warn","count":2,'
                    '"tags":["api","db"],"ctx":{"request_id":"r2"}}',
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        self.candidate_log.write_text(
            self.baseline_log.read_text(encoding="utf-8"), encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _capture(self) -> int:
        return main(
            [
                "capture",
                "--input",
                str(self.baseline_log),
                "--output",
                str(self.baseline_contract),
            ]
        )

    def test_capture_check_and_diff_pass(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(0, self._capture())
            self.assertIn(ATTRIBUTION, stdout.getvalue())
        contract = json.loads(self.baseline_contract.read_text(encoding="utf-8"))
        self.assertEqual(ATTRIBUTION, contract["attribution"])
        self.assertEqual(2, contract["record_count"])
        self.assertIn("$.ctx.request_id", contract["fields"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                0,
                main(
                    [
                        "check",
                        "--baseline",
                        str(self.baseline_contract),
                        "--input",
                        str(self.candidate_log),
                        "--format",
                        "json",
                        "--output",
                        str(self.report),
                    ]
                ),
            )
        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual("PASS", report["status"])
        self.assertEqual(ATTRIBUTION, report["attribution"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                0,
                main(
                    [
                        "diff",
                        "--baseline",
                        str(self.baseline_contract),
                        "--candidate",
                        str(self.baseline_contract),
                    ]
                ),
            )

    def test_check_detects_drift_and_fails(self) -> None:
        with redirect_stdout(io.StringIO()):
            self.assertEqual(0, self._capture())
        self.candidate_log.write_text(
            "\n".join(
                [
                    '{"ts":"2026-01-01T00:00:00Z","level":"info","count":"one",'
                    '"tags":["api"],"ctx":{}}',
                    '{"ts":"2026-01-01T00:00:01Z","level":"info","count":"two",'
                    '"tags":["api","db"],"extra":"x","ctx":{}}',
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(
                [
                    "check",
                    "--baseline",
                    str(self.baseline_contract),
                    "--input",
                    str(self.candidate_log),
                    "--format",
                    "text",
                ]
            )
        self.assertEqual(1, code)
        output = stdout.getvalue()
        self.assertIn("status: FAIL", output)
        self.assertIn("LP004", output)
        self.assertIn("LP002", output)
        self.assertIn(ATTRIBUTION, output)

    def test_rules_outputs_sarif_rejection_and_json(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(0, main(["rules", "--format", "json"]))
        catalog = json.loads(stdout.getvalue())
        self.assertEqual(ATTRIBUTION, catalog["attribution"])
        self.assertTrue(catalog["rules"])
        stderr = io.StringIO()
        with patch("sys.stderr", stderr):
            code = main(["rules", "--format", "sarif"])
        self.assertEqual(2, code)
        self.assertIn(ATTRIBUTION, stderr.getvalue())

    def test_capture_stdin(self) -> None:
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO('{"ok":true}\n')):
            with redirect_stdout(stdout):
                code = main(["capture", "--input", "-"])
        self.assertEqual(0, code)
        contract = json.loads(stdout.getvalue())
        self.assertEqual("stdin", contract["source"])
        self.assertEqual(ATTRIBUTION, contract["attribution"])

    def test_invalid_input_returns_two(self) -> None:
        bad = self.root / "bad.ndjson"
        bad.write_text('{"a":1,"a":2}\n', encoding="utf-8")
        stderr = io.StringIO()
        with patch("sys.stderr", stderr):
            code = main(
                [
                    "check",
                    "--baseline",
                    str(self.baseline_contract),
                    "--input",
                    str(bad),
                ]
            )
        self.assertEqual(2, code)
        self.assertIn(ATTRIBUTION, stderr.getvalue())


if __name__ == "__main__":
    unittest.main()


__all__ = ["CliAttributionTests", "CliWorkflowTests", "TOOL_NAME"]
