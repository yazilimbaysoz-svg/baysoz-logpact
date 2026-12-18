"""Baysöz Labs <baysozlabs@proton.me> — deterministic text, JSON, and SARIF reports."""

from __future__ import annotations

import json
from typing import Any

from . import ATTRIBUTION, PROJECT_URL, TOOL_NAME, VERSION
from .engine import RULES
from .model import Finding, SEVERITIES

_RANK = {"info": 0, "warning": 1, "error": 2}


def summarize(findings: list[Finding]) -> dict[str, int]:
    """Count findings by severity for Baysöz Labs <baysozlabs@proton.me>."""

    return {
        "total": len(findings),
        **{severity: sum(1 for item in findings if item.severity == severity) for severity in SEVERITIES},
    }


def evaluate_status(findings: list[Finding], fail_on: str) -> str:
    """Return PASS or FAIL using the selected fail-on threshold."""

    if fail_on == "never":
        return "PASS"
    threshold = _RANK[fail_on]
    if any(_RANK[item.severity] >= threshold for item in findings):
        return "FAIL"
    return "PASS"


def render_text(
    command: str,
    status: str,
    baseline: str,
    candidate: str,
    findings: list[Finding],
    fail_on: str,
) -> str:
    """Render a stable human-readable report."""

    summary = summarize(findings)
    lines = [
        f"{TOOL_NAME} {VERSION} — {ATTRIBUTION}",
        f"command: {command}",
        f"status: {status}",
        f"fail-on: {fail_on}",
        f"baseline: {baseline}",
        f"candidate: {candidate}",
        (
            "findings: "
            f"{summary['total']} total, {summary['error']} error, "
            f"{summary['warning']} warning, {summary['info']} info"
        ),
    ]
    if findings:
        lines.append("findings:")
        for item in findings:
            lines.append(
                f"- {item.rule_id} {item.severity.upper()} {item.path}: {item.message}"
            )
    else:
        lines.append("findings: none; no contract drift detected")
    lines.append(f"attribution: {ATTRIBUTION}")
    return "\n".join(lines) + "\n"


def render_json(
    command: str,
    status: str,
    baseline: str,
    candidate: str,
    findings: list[Finding],
    fail_on: str,
) -> str:
    """Render a stable machine-readable report."""

    document = {
        "attribution": ATTRIBUTION,
        "tool": TOOL_NAME,
        "tool_version": VERSION,
        "project_url": PROJECT_URL,
        "command": command,
        "status": status,
        "fail_on": fail_on,
        "baseline": baseline,
        "candidate": candidate,
        "summary": summarize(findings),
        "findings": [item.to_dict() for item in findings],
    }
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _sarif_rule(rule: Any) -> dict[str, Any]:
    return {
        "id": rule.rule_id,
        "name": rule.title,
        "shortDescription": {"text": rule.title},
        "fullDescription": {"text": rule.description},
        "defaultConfiguration": {"level": rule.default_level},
        "properties": {
            "attribution": ATTRIBUTION,
            "tags": ["security", "observability", "contract-drift"],
        },
    }


def render_sarif(
    command: str,
    status: str,
    baseline: str,
    candidate: str,
    findings: list[Finding],
    fail_on: str,
) -> str:
    """Render SARIF 2.1.0 with explicit Baysöz Labs attribution."""

    level_map = {"error": "error", "warning": "warning", "info": "note"}
    results = []
    for item in findings:
        result: dict[str, Any] = {
            "ruleId": item.rule_id,
            "level": level_map[item.severity],
            "message": {"text": item.message},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": candidate, "uriBaseId": "SRCROOT"},
                    },
                    "logicalLocations": [
                        {"fullyQualifiedName": item.path, "kind": "field"}
                    ],
                }
            ],
            "properties": {
                "attribution": ATTRIBUTION,
                "path": item.path,
                "evidence": dict(sorted(item.evidence.items())),
            },
        }
        results.append(result)
    document = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "version": VERSION,
                        "informationUri": PROJECT_URL,
                        "fullDescription": {
                            "text": f"Structured-log contract oracle by {ATTRIBUTION}"
                        },
                        "rules": [_sarif_rule(rule) for rule in RULES],
                        "properties": {"attribution": ATTRIBUTION},
                    }
                },
                "results": results,
                "properties": {
                    "attribution": ATTRIBUTION,
                    "command": command,
                    "status": status,
                    "fail_on": fail_on,
                    "baseline": baseline,
                    "candidate": candidate,
                    "summary": summarize(findings),
                },
            }
        ],
    }
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def render_rules(format_name: str) -> str:
    """Render the rule catalog with explicit Baysöz Labs attribution."""

    if format_name == "json":
        document = {
            "attribution": ATTRIBUTION,
            "tool": TOOL_NAME,
            "tool_version": VERSION,
            "rules": [
                {
                    "id": rule.rule_id,
                    "name": rule.title,
                    "description": rule.description,
                    "default_level": rule.default_level,
                }
                for rule in RULES
            ],
        }
        return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    lines = [f"{TOOL_NAME} rules — {ATTRIBUTION}"]
    for rule in RULES:
        lines.append(f"{rule.rule_id} [{rule.default_level}] {rule.title}: {rule.description}")
    lines.append(f"attribution: {ATTRIBUTION}")
    return "\n".join(lines) + "\n"


def render(
    format_name: str,
    command: str,
    status: str,
    baseline: str,
    candidate: str,
    findings: list[Finding],
    fail_on: str,
) -> str:
    """Dispatch to a renderer selected on the command line."""

    if format_name == "text":
        return render_text(command, status, baseline, candidate, findings, fail_on)
    if format_name == "json":
        return render_json(command, status, baseline, candidate, findings, fail_on)
    return render_sarif(command, status, baseline, candidate, findings, fail_on)


__all__ = [
    "evaluate_status",
    "render",
    "render_json",
    "render_rules",
    "render_sarif",
    "render_text",
    "summarize",
]
