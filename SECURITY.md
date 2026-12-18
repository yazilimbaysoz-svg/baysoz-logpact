<!-- Baysöz Labs <baysozlabs@proton.me> -->

# Security policy — Baysöz Labs

Owner: Baysöz Labs <baysozlabs@proton.me>.

## Scope

`baysoz-logpact` processes untrusted NDJSON logs, contract JSON, and policy JSON
in developer workstations and CI runners. It is designed to fail closed without
executing input.

## Threats addressed

- **Parser differentials:** duplicate JSON keys are rejected.
- **Numeric smuggling:** `NaN`, `Infinity`, and overflowing exponents are rejected.
- **Resource exhaustion:** explicit bounds cover file bytes, line bytes, records,
  nesting depth, key count, array length, key length, path length, string length,
  and cardinality.
- **Secret exposure:** raw scalar values never enter contracts or reports; stable
  blake2b digests and aggregate counts are exported instead.
- **Code execution:** no dynamic evaluation, subprocess execution, plugin loading,
  deserialization of objects, or network access exists in the runtime path.
- **Path ambiguity:** object keys are escaped before flattening, preventing
  collisions between literal dots, brackets, and structural separators.

## Operating guidance

- Run `capture` on known-good production samples, not attacker-controlled streams,
  unless the resource bounds are deliberately reviewed.
- Commit the captured contract in version control and require review for changes.
- Use `--fail-on error` for hard CI gates and `--fail-on warning` during onboarding.
- Treat SARIF output as evidence for reviewers, not as an auto-merge signal.

## Supported versions

The latest Python 3.13+ release is supported. Security fixes are released as
patch versions.

## Reporting

Report vulnerabilities privately to baysozlabs@proton.me. Include reproduction
inputs, affected version, impact, and suggested remediation. Do not open a public
issue before coordinated disclosure.

Baysöz Labs <baysozlabs@proton.me>
