<!-- Baysöz Labs <baysozlabs@proton.me> -->

# Changelog — Baysöz Labs

Owner: Baysöz Labs <baysozlabs@proton.me>.

## [0.1.0] — 2026-12-18

### Added

- Deterministic `capture`, `check`, `diff`, and `rules` commands.
- Strict bounded NDJSON ingestion with duplicate-key and non-finite rejection.
- Canonical path flattening, type-domain inference, nullability tracking,
  blake2b value digests, cardinality tracking, and array geometry tracking.
- Thirteen documented drift rules with explicit evidence.
- Text, JSON, and SARIF 2.1.0 report formats.
- Machine-checkable policy with required paths, forbidden paths, and per-path
  cardinality limits.
- Python 3.13+ packaging, CI workflow, and adversarial test suite.
- Explicit Baysöz Labs attribution in source, documentation, and CLI output.
- Enum drift suppression on paths with incompatible type-domain changes.

Baysöz Labs <baysozlabs@proton.me>
