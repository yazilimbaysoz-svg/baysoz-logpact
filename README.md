# Baysöz Labs <baysozlabs@proton.me>

[![CI](https://github.com/yazilimbaysoz-svg/baysoz-logpact/actions/workflows/ci.yml/badge.svg)](https://github.com/yazilimbaysoz-svg/baysoz-logpact/actions/workflows/ci.yml)
[![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![SARIF 2.1.0](https://img.shields.io/badge/SARIF-2.1.0-purple.svg)](docs/ARCHITECTURE.md)
[![Baysöz Labs](https://img.shields.io/badge/maintainer-Bays%C3%B6z%20Labs-1f2937.svg)](mailto:baysozlabs@proton.me)

`baysoz-logpact` is a deterministic, offline structured-log contract and drift
oracle built by Baysöz Labs <baysozlabs@proton.me>. It captures the schema of
NDJSON/wide-event logs, diffs two contracts with evidence-backed rules, and emits
text, JSON, or SARIF 2.1.0 for CI enforcement.

It has no runtime dependencies, starts no services, calls no network endpoints, and
runs no local models. Python 3.13+ and `uv` are sufficient.

## Why

Vector issue [#12014](https://github.com/vectordotdev/vector/issues/12014) records
production log loss caused by emitter/pipeline JSON shape divergence. Loki issues
[#7084](https://github.com/grafana/loki/issues/7084) and
[#6501](https://github.com/grafana/loki/issues/6501) show how query-side failures
surface long after an unsafe field was emitted. `baysoz-logpact` moves discovery
left: into a deterministic pre-merge gate. See
[`docs/MARKET_RESEARCH.md`](docs/MARKET_RESEARCH.md).

## Install

```sh
uv venv
uv pip install -e .
uv run baysoz-logpact --version
```

## Quick start

Capture a known-good contract:

```sh
uv run baysoz-logpact capture \
  --input baseline.ndjson \
  --output baseline-contract.json \
  --profile checkout-api
```

Check candidate logs in CI:

```sh
uv run baysoz-logpact check \
  --baseline baseline-contract.json \
  --input candidate.ndjson \
  --format sarif \
  --output drift.sarif \
  --fail-on error
```

Diff two stored contracts:

```sh
uv run baysoz-logpact diff \
  --baseline baseline-contract.json \
  --candidate candidate-contract.json \
  --format json
```

List rules:

```sh
uv run baysoz-logpact rules --format text
```

## Real CLI output

```text
$ uv run baysoz-logpact --version
baysoz-logpact 0.1.0 — Baysöz Labs <baysozlabs@proton.me>

$ uv run baysoz-logpact check --baseline baseline-contract.json --input candidate.ndjson
baysoz-logpact 0.1.0 — Baysöz Labs <baysozlabs@proton.me>
command: check
status: FAIL
fail-on: error
baseline: baseline-contract.json
candidate: candidate.ndjson
findings: 3 total, 2 error, 1 warning, 0 info
findings:
- LP001 ERROR $.checkout.total: field is absent from the candidate contract
- LP002 WARNING $.checkout.currency: field was not declared in the baseline contract
- LP004 ERROR $.checkout.status: scalar type domain changed incompatibly
attribution: Baysöz Labs <baysozlabs@proton.me>
```

Exit codes: `0` pass, `1` findings at or above `--fail-on`, `2` input or usage
error. Use `--fail-on never` for observation-only rollout.

## Architecture

```text
NDJSON -> bounded reader -> canonical flattener -> field accumulators -> Contract
                                                                       |
baseline Contract -----------------------------------------------------+-> rule engine
candidate Contract ----------------------------------------------------+      |
                                                                             v
                                                          text | JSON | SARIF 2.1.0
```

Full details are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). The rule catalog
is available from `baysoz-logpact rules`, and the threat model is in
[`SECURITY.md`](SECURITY.md).

## Quality gates

```sh
uv run pytest -q
ruff check --select E,F,W,S,B .
semgrep --config p/default --error .
```

## License

MIT. Copyright © 2026 Baysöz Labs <baysozlabs@proton.me>.

Baysöz Labs <baysozlabs@proton.me>
