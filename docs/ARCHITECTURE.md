<!-- Baysöz Labs <baysozlabs@proton.me> -->

# Architecture — Baysöz Labs

Owner: Baysöz Labs <baysozlabs@proton.me>.

## System boundary

`baysoz-logpact` is a single-process Python 3.13+ CLI and importable library. It
never opens a socket, starts a service, invokes a local model, or executes input.
It reads bounded UTF-8 NDJSON, builds a deterministic contract, compares contracts,
and renders stable reports.

```text
NDJSON -> bounded reader -> path flattener -> field accumulators -> Contract
                                                                  |
baseline Contract -----------------------------------------------+-> rule engine
candidate Contract ----------------------------------------------+      |
                                                                       v
                                                     text | JSON | SARIF 2.1.0
```

## Modules

- `baysoz_logpact.ingest`: strict JSON parsing, duplicate-key rejection,
  non-finite number rejection, resource limits, canonical path flattening, and
  blake2b value digests.
- `baysoz_logpact.model`: frozen `Contract`, `FieldStats`, and `Finding` records.
- `baysoz_logpact.engine`: policy validation and deterministic drift rules.
- `baysoz_logpact.report`: fixed text, JSON, and SARIF 2.1.0 renderers.
- `baysoz_logpact.cli`: `capture`, `check`, `diff`, and `rules` commands.

## Canonical paths

Object keys are escaped before joining: `~` -> `~0`, `.` -> `~1`, `[` -> `~2`,
and `]` -> `~3`. Arrays become `[*]`. For example:

```json
{"ctx":{"request.id":"x"},"tags":["a","b"]}
```

produces `$.ctx.request~1id` and `$.tags[*]`. The array field itself records
maximum observed length; array children record their own type and cardinality.

## Type domain

The accepted JSON type names are `null`, `boolean`, `integer`, `number`, `string`,
`array`, and `object`. Integer-to-number widening is a separate informational
rule (`LP005`) instead of an incompatible `LP004` failure. Structural changes
between scalar, array, and object domains are always `LP004`.

## Cardinality and privacy

Each scalar value is canonicalized with its type tag and hashed using blake2b
with a 12-byte digest. Contracts export at most `--max-digests` sorted digests
per field and at most `--max-cardinality` distinct values internally. Raw values
are never exported into reports. Cardinality equality above the internal cap is
reported as inexact, preventing false certainty.

## Rule catalog

- `LP001`: required field removed.
- `LP002`: materially present new field.
- `LP003`: presence regression.
- `LP004`: incompatible type or structural change.
- `LP005`: integer to number widening.
- `LP006`: nullability increase.
- `LP007`: bounded enum growth.
- `LP008`: bounded enum shrink.
- `LP009`: enum became unbounded or exceeded policy.
- `LP010`: cardinality explosion.
- `LP011`: array growth.
- `LP012`: policy-required path missing.
- `LP013`: policy-forbidden path present.

Rules are sorted by rule id, path, and message. Enum rules are suppressed on a
path whose scalar or structural type domain already changed, preventing redundant
digest drift from masking the root cause. Reports contain no timestamps, random
identifiers, hostnames, or environment data.

## Failure model

Exit codes:

- `0`: command succeeded; CI gate passed.
- `1`: findings at or above `--fail-on`.
- `2`: input, contract, policy, or usage error.

`--fail-on never` still emits findings but always returns `0`, allowing
observation-only rollout.

## Security properties

- Duplicate JSON keys are rejected to prevent parser differential attacks.
- `NaN`, `Infinity`, and finite-overflow floats are rejected.
- Inputs are bounded by file size, line size, record count, depth, key count,
  array length, key length, path length, string length, and cardinality.
- No subprocesses, dynamic evaluation, deserialization of code, or network I/O.

Baysöz Labs <baysozlabs@proton.me>
