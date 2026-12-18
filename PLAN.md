<!-- Baysöz Labs <baysozlabs@proton.me> -->

# Plan — Baysöz Labs

Owner: Baysöz Labs <baysozlabs@proton.me>.

## Phase 1 — ecosystem validation (complete)

- Mined live `gh search repos` and `gh search issues` results for Loki, Vector,
  Jaeger, OpenObserve, OTel Collector, and SigLens.
- Mapped the unserved application-log contract layer against the existing
  Baysöz Labs portfolio in `docs/MARKET_RESEARCH.md`.

## Phase 2 — implementation (complete)

- Python 3.13+ package with zero runtime dependencies.
- Bounded strict NDJSON ingestion with duplicate-key and non-finite rejection.
- Canonical flattened field paths, type domains, nullability, digests,
  cardinality, and array geometry.
- Deterministic 13-rule diff engine with machine-checkable policy.
- Text, JSON, and SARIF 2.1.0 renderers with explicit attribution.

## Phase 3 — zero-defect gates (complete)

Required commands:

```sh
uv venv
uv pip install -e .
uv pip install pytest
uv run pytest -q
ruff check --select E,F,W,S,B .
semgrep --config p/default --error .
```

Acceptance: all tests pass; ruff and semgrep report zero findings.

## Phase 4 — Supreme Grand Jury Tribunal (complete)

The jury executes the built CLI against adversarial corpora covering duplicate
keys, non-finite numbers, malformed lines, depth and array bombs, type flips,
nullability drift, enum growth and shrink, cardinality explosion, array growth,
and policy bypass. Verdicts are recorded in `docs/TRIBUNAL.md`.

## Phase 5 — release (complete)

- Public repository under `yazilimbaysoz-svg`.
- Topics: `observability`, `structured-logging`, `contract-testing`, `sarif`,
  `ci`, `python`, `ndjson`, `baysöz-labs`.
- Machine-readable showcase result written outside the repository.

Baysöz Labs <baysozlabs@proton.me>
