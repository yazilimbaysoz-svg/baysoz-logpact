<!-- Baysöz Labs <baysozlabs@proton.me> -->

# Market research — Baysöz Labs

Research date: 2026-12-18. Owner: Baysöz Labs <baysozlabs@proton.me>.

## Decision

Build `baysoz-logpact`, an offline, deterministic structured-log contract and drift
oracle for Python 3.13+. It captures an exact, bounded schema of NDJSON logs, then
diffs two contracts with evidence-backed rules and emits text, JSON, or SARIF 2.1.0.

The project is not a collector, dashboard, or toy formatter. It is a CI gate for a
production failure mode that high-star observability ecosystems still leave to
runtime discovery: silent changes to the shape, type domain, nullability, enum
domain, cardinality, and array geometry of emitted logs.

## Live ecosystem evidence

Data below came from `gh api`, `gh search repos`, and `gh search issues` on
2026-12-18.

| Ecosystem | Stars | Why relevant |
| --- | ---: | --- |
| `grafana/loki` | 29,621 | Logs-as-a-platform; query and label failures are expensive at scale |
| `vectordotdev/vector` | 23,138 | Central structured-log transformation pipeline |
| `jaegertracing/jaeger` | 23,539 | High-star tracing platform with structured operational logs |
| `openobserve/openobserve` | 23,457 | High-star unified telemetry platform |
| `open-telemetry/opentelemetry-collector` | 7,888 | De facto telemetry pipeline configuration surface |
| `siglens/siglens` | 1,775 | Cost-focused log analytics ecosystem |

Concrete open issues mined from these ecosystems:

- `grafana/loki#7084`, "loki failing when querying huge data", 53 comments, open and
  updated 2026-02-09. Large-data query instability makes pre-query contract and
  cardinality control valuable.
- `grafana/loki#6501`, "Loki gets OOM killed when issuing a simple query", 29 comments.
- `grafana/loki#3045`, "maximum of series (500) reached for a single query", 45 comments.
- `vectordotdev/vector#12014`, "Vector randomly stops shipping certain k8s logs",
  73 comments, open and updated 2026-12-16. The issue includes repeated
  `parse_json` mapping failures from trailing characters: exactly the kind of
  emitter/pipeline contract divergence `baysoz-logpact` detects before deployment.
- `vectordotdev/vector#21655`, "Vector-agent hits OOM every hour", 40 comments.
- `open-telemetry/opentelemetry-collector#9769`, "Improve otel collector
  configuration w/ JSON schema", 34 comments. The ecosystem still wants static,
  schema-aware validation rather than runtime discovery.

Search results for the adjacent niche are sparse:

- `gh search repos "structured logging contract"` returned only `logslines` (1 star)
  and `LogSchema` (0 stars), both language- or framework-specific.
- `gh search repos "wide event logging"` returned mostly small 2026 projects with
  0-21 stars, showing a strong emerging practice but no dominant contract oracle.
- `gh search repos "ndjson schema drift"` returned no direct competitor.
- `gh search repos "high cardinality logs"` returned no direct static CI oracle.

## Non-redundancy against the existing Baysöz Labs portfolio

The existing portfolio contains OTLP log-record conformance (`baysoz-logcanon`),
LogQL linting (`baysoz-logqlgate`), syslog conformance (`baysoz-syslogcanon`),
Grok portability (`baysoz-groklattice`), metric exposition contracts
(`baysoz-metricpact`), cardinality controls for metrics (`baysoz-cardguard`), and
secret leakage detection (`baysoz-telemleak`). None of them captures a general
NDJSON/wide-event application log contract and diffs it for structural drift.

`baysoz-logpact` therefore fills a distinct layer: the application emitter
contract that sits upstream of Vector, Loki, OpenObserve, SigLens, and OTel
Collector pipelines.

## Why this is needed in 2026-2027

- Wide-event logging is moving structured fields into one high-information record;
  every new field is both a query asset and a cardinality liability.
- AI-assisted services change logging code quickly, often without contract review.
- SARIF 2.1.0 is already the common CI finding interchange format.
- Registry and pipeline teams need deterministic, offline gates: no agent, no
  network call, no telemetry backend, and no model inference.

## Acceptance criteria

1. Capture is byte-stable for the same NDJSON input.
2. Every finding maps to a documented rule and observed aggregate evidence.
3. Checks never print raw field values; only irreversible digests and counts.
4. Text, JSON, and SARIF outputs include Baysöz Labs attribution.
5. Zero runtime dependencies; Python 3.13+ and `uv` only.
6. `pytest`, `ruff`, and `semgrep p/default` gates report zero defects.

Baysöz Labs <baysozlabs@proton.me>
