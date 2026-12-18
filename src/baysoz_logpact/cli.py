"""Baysöz Labs <baysozlabs@proton.me> — command-line interface."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

from . import ATTRIBUTION, TOOL_NAME, VERSION
from .engine import Policy, compare_contracts
from .errors import InputError, LogPactError
from .ingest import IngestConfig, ingest_source
from .model import Contract
from .report import evaluate_status, render, render_rules

_MAX_POLICY_BYTES = 4 * 1024 * 1024


def _version_text() -> str:
    return f"{TOOL_NAME} {VERSION} — {ATTRIBUTION}"


def _epilog() -> str:
    return f"Attribution: {ATTRIBUTION}. Zero services, zero network calls, deterministic output."


def _positive_int(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        msg = f"expected a positive integer, got {raw!r}"
        raise argparse.ArgumentTypeError(msg) from exc
    if value < 1:
        msg = f"expected a positive integer, got {raw!r}"
        raise argparse.ArgumentTypeError(msg)
    return value


def _unit_float(raw: str) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        msg = f"expected a number between 0 and 1, got {raw!r}"
        raise argparse.ArgumentTypeError(msg) from exc
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        msg = f"expected a number between 0 and 1, got {raw!r}"
        raise argparse.ArgumentTypeError(msg)
    return value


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


def _load_json(path: str | Path, label: str, limit: int = _MAX_POLICY_BYTES) -> Any:
    target = Path(path)
    if not target.is_file():
        msg = f"{label} is not a regular file: {target}"
        raise InputError(msg)
    size = target.stat().st_size
    if size > limit:
        msg = f"{label} exceeds {limit} bytes"
        raise InputError(msg)
    try:
        text = target.read_text(encoding="utf-8-sig")
        value = json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        msg = f"cannot read {label}: {exc}"
        raise InputError(msg) from exc
    return value


def _load_contract(path: str) -> Contract:
    return Contract.from_dict(_load_json(path, "contract"))


def _load_policy(path: str | None) -> Policy:
    if path is None:
        return Policy()
    return Policy.from_dict(_load_json(path, "policy"))


def _write_output(text: str, output: str | None) -> None:
    if output is None or output == "-":
        sys.stdout.write(text)
        return
    target = Path(output)
    target.write_text(text, encoding="utf-8")


def _emit_confirmation(output: str, what: str) -> None:
    sys.stdout.write(f"{what} written to {output} — {ATTRIBUTION}\n")


def _add_ingest_limits(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--max-records",
        type=_positive_int,
        default=IngestConfig.max_records,
        help="maximum NDJSON records (default: %(default)s)",
    )
    parser.add_argument(
        "--max-line-bytes",
        type=_positive_int,
        default=IngestConfig.max_line_bytes,
        help="maximum bytes per line (default: %(default)s)",
    )
    parser.add_argument(
        "--max-depth",
        type=_positive_int,
        default=IngestConfig.max_depth,
        help="maximum JSON nesting depth (default: %(default)s)",
    )
    parser.add_argument(
        "--max-cardinality",
        type=_positive_int,
        default=IngestConfig.max_cardinality,
        help="distinct value samples per path (default: %(default)s)",
    )
    parser.add_argument(
        "--max-digests",
        type=_positive_int,
        default=IngestConfig.max_digests,
        help="exported digests per path (default: %(default)s)",
    )


def _config_from_args(args: argparse.Namespace) -> IngestConfig:
    return IngestConfig(
        max_records=args.max_records,
        max_line_bytes=args.max_line_bytes,
        max_depth=args.max_depth,
        max_cardinality=args.max_cardinality,
        max_digests=args.max_digests,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the documented Baysöz Labs argument parser."""

    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description=f"Structured-log contract oracle by {ATTRIBUTION}.",
        epilog=_epilog(),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=_version_text(),
        help="show version and Baysöz Labs attribution",
    )
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    capture = subparsers.add_parser(
        "capture",
        description=f"Capture a deterministic NDJSON contract — {ATTRIBUTION}.",
        epilog=_epilog(),
        help="infer a contract from NDJSON records",
    )
    capture.add_argument(
        "--input", required=True, help="NDJSON path, or - for standard input"
    )
    capture.add_argument(
        "--output", help="contract JSON path, or - for standard output (default: -)"
    )
    capture.add_argument("--profile", default="default", help="logical contract profile")
    _add_ingest_limits(capture)

    check = subparsers.add_parser(
        "check",
        description=f"Check NDJSON against a baseline contract — {ATTRIBUTION}.",
        epilog=_epilog(),
        help="check live NDJSON against a captured contract",
    )
    check.add_argument("--baseline", required=True, help="baseline contract JSON path")
    check.add_argument(
        "--input", required=True, help="candidate NDJSON path, or - for standard input"
    )
    check.add_argument("--policy", help="optional policy JSON path")
    check.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help="report format (default: text)",
    )
    check.add_argument(
        "--fail-on",
        choices=("error", "warning", "info", "never"),
        default="error",
        help="minimum severity that fails the gate (default: error)",
    )
    check.add_argument("--output", help="report path, or - for standard output")
    _add_ingest_limits(check)

    diff = subparsers.add_parser(
        "diff",
        description=f"Diff two captured contracts — {ATTRIBUTION}.",
        epilog=_epilog(),
        help="compare two deterministic contracts",
    )
    diff.add_argument("--baseline", required=True, help="baseline contract JSON path")
    diff.add_argument("--candidate", required=True, help="candidate contract JSON path")
    diff.add_argument("--policy", help="optional policy JSON path")
    diff.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help="report format (default: text)",
    )
    diff.add_argument(
        "--fail-on",
        choices=("error", "warning", "info", "never"),
        default="error",
        help="minimum severity that fails the gate (default: error)",
    )
    diff.add_argument("--output", help="report path, or - for standard output")

    rules = subparsers.add_parser(
        "rules",
        description=f"List deterministic drift rules — {ATTRIBUTION}.",
        epilog=_epilog(),
        help="list all rule identifiers and semantics",
    )
    rules.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help="rule catalog format (default: text)",
    )
    rules.add_argument("--output", help="report path, or - for standard output")

    return parser


def _run_capture(args: argparse.Namespace) -> int:
    config = _config_from_args(args)
    contract = ingest_source(args.input, config)
    document = contract.to_dict()
    document["profile"] = args.profile
    text = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    _write_output(text, args.output)
    if args.output and args.output != "-":
        _emit_confirmation(args.output, "contract")
    return 0


def _report(
    command: str,
    baseline: str,
    candidate: str,
    findings: list[Any],
    args: argparse.Namespace,
) -> int:
    status = evaluate_status(findings, args.fail_on)
    output = render(
        args.format, command, status, baseline, candidate, findings, args.fail_on
    )
    _write_output(output, args.output)
    if args.output and args.output != "-":
        _emit_confirmation(args.output, "report")
    return 1 if status == "FAIL" else 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a deterministic process exit code."""

    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "capture":
            return _run_capture(args)
        if args.command == "check":
            baseline = _load_contract(args.baseline)
            policy = _load_policy(args.policy)
            candidate = ingest_source(args.input, _config_from_args(args))
            findings = compare_contracts(baseline, candidate, policy)
            return _report(
                "check", args.baseline, args.input, findings, args
            )
        if args.command == "diff":
            baseline = _load_contract(args.baseline)
            candidate = _load_contract(args.candidate)
            policy = _load_policy(args.policy)
            findings = compare_contracts(baseline, candidate, policy)
            return _report(
                "diff", args.baseline, args.candidate, findings, args
            )
        if args.command == "rules":
            if args.format == "sarif":
                msg = "sarif is reserved for finding reports; use text or json"
                raise InputError(msg)
            _write_output(render_rules(args.format), args.output)
            if args.output and args.output != "-":
                _emit_confirmation(args.output, "rule catalog")
            return 0
        msg = f"unknown command: {args.command}"
        raise InputError(msg)
    except LogPactError as exc:
        sys.stderr.write(f"{TOOL_NAME} {VERSION}: error: {exc} — {ATTRIBUTION}\n")
        return 2


__all__ = ["build_parser", "main"]
