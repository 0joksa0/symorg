# Session Note

Date: 2026-04-14

## Goal

Produce a paper-useful contrast between two system regimes:

1. Scenario A: `service_a` dominant bottleneck
2. Scenario B: `service_b` dominant bottleneck

## Setup Files

- `.env.scenario_a_upstream_bottleneck`
- `.env.scenario_b_downstream_bottleneck`
- `docker-compose.no-host-gateway.yml`
- `scripts/bottleneck_summary.py`
- `results/bottleneck_contrast_summary_20260414.md`

## Scenario A

Uses the current two-B-visit architecture with:

- `MAX_CONCURRENCY_GATEWAY=96`
- `MAX_CONCURRENCY_A=40`
- `MAX_CONCURRENCY_B=8`
- `SERVICE_B_CPU_MS=20.0`
- `SERVICE_B_IO_MS=100.0`

Relevant runs:

- medium: `results/manifests/medium_load/20260413_221401.json`
- high: `results/manifests/high_load/20260413_223034.json`

Interpretation:

- `medium_load` is below the queueing threshold: no dominant queue bottleneck.
- `high_load` is the useful A-bottleneck run:
  - throughput `23.945 req/s`
  - avg latency `3.281s`
  - Locust p95 latency `3.300s`
  - `service_a` queue wait `1.604s`
  - `service_b` queue wait `~0s`
  - `service_a` util proxy `0.997`
  - `service_b` util proxy `0.872`
  - failures `0`
  - dominant bottleneck: `service_a`

## Scenario B

Uses the same two-B-visit architecture, but changes capacity/service-time parameters:

- `MAX_CONCURRENCY_GATEWAY=160`
- `MAX_CONCURRENCY_A=160`
- `MAX_CONCURRENCY_B=4`
- `SERVICE_B_CPU_MS=20.0`
- `SERVICE_B_IO_MS=150.0`
- gateway and A downstream timeouts raised to `15.0s` to avoid timeout artifacts

Relevant runs:

- medium: `results/manifests/medium_load/20260413_231052.json`
- high: `results/manifests/high_load/20260413_231417.json`

Interpretation:

- `medium_load`:
  - throughput `11.728 req/s`
  - avg latency `3.204s`
  - Locust p95 latency `3.300s`
  - `service_a` queue wait `~0s`
  - `service_b` queue wait `1.386s`
  - `service_a` util proxy `0.235`
  - `service_b` util proxy `1.000`
  - failures `0`
  - dominant bottleneck: `service_b`
- `high_load`:
  - throughput `11.782 req/s`
  - avg latency `6.748s`
  - Locust p95 latency `6.800s`
  - `service_a` queue wait `~0s`
  - `service_b` queue wait `3.160s`
  - `service_a` util proxy `0.490`
  - `service_b` util proxy `0.999`
  - failures `0`
  - dominant bottleneck: `service_b`

## Near Saturation

Not run. The B scenario already shows a clear downstream queue bottleneck under both `medium_load` and `high_load` with zero failures. `near_saturation` would mainly increase timeout risk and is not needed for the paper contrast.

## Notes

Use Locust p95 from the stats CSV for paper latency percentiles. Prometheus p95 remains in aggregate JSON, but the configured histogram buckets are too coarse for the high-latency B run.
