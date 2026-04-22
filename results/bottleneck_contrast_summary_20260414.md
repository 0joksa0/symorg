# Bottleneck Contrast Experiment Summary

Date: 2026-04-14

## Purpose

Create an academically useful contrast between two regimes of the same microservice system:

- Scenario A: upstream bottleneck due to blocking/sequential dependency in `service_a`
- Scenario B: downstream bottleneck due to limited `service_b` capacity and increased `service_b` service time

Latency p95 in this summary uses Locust CSV percentiles. Prometheus histogram p95 is still stored in aggregate JSON files, but it is coarse for the high-latency B scenario because the configured histogram buckets cap near 5s.

## Experimental Setups

### Scenario A: Upstream Bottleneck Due To Blocking/Sequential Dependency

Preset file:

- `.env.scenario_a_upstream_bottleneck`

Key configuration:

- `MAX_CONCURRENCY_GATEWAY=96`
- `MAX_CONCURRENCY_A=40`
- `MAX_CONCURRENCY_B=8`
- `SERVICE_B_CPU_MS=20.0`
- `SERVICE_B_IO_MS=100.0`
- `service_a` performs two sequential calls to `service_b`

Rationale:

`service_a` holds its worker slot while it performs two sequential downstream calls. Under high load, this creates upstream blocking: `service_a` saturates and accumulates queue wait even though `service_b` is highly utilized.

### Scenario B: Downstream Bottleneck Due To Limited Capacity / Increased Service Time

Preset file:

- `.env.scenario_b_downstream_bottleneck`

Key configuration:

- `MAX_CONCURRENCY_GATEWAY=160`
- `MAX_CONCURRENCY_A=160`
- `MAX_CONCURRENCY_B=4`
- `SERVICE_B_CPU_MS=20.0`
- `SERVICE_B_IO_MS=150.0`
- `GATEWAY_DOWNSTREAM_TIMEOUT_SECONDS=15.0`
- `A_DOWNSTREAM_TIMEOUT_SECONDS=15.0`
- `service_a` performs two sequential calls to `service_b`

Rationale:

Upstream capacity is increased so that gateway and `service_a` do not become the first queueing point. `service_b` has fewer worker slots and a longer service demand, so the downstream service becomes the capacity-limited resource and accumulates queue wait.

## Results

| Scenario | Load | Manifest | Throughput req/s | Avg latency s | p95 latency s | Gateway queue s | A queue s | B queue s | A util proxy | B util proxy | Failures | Dominant bottleneck |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A upstream | medium_load | `results/manifests/medium_load/20260413_221401.json` | 24.109 | 1.459 | 1.500 | 0.000003 | 0.000004 | 0.000001 | 0.877 | 0.873 | 0 | none under medium load |
| A upstream | high_load | `results/manifests/high_load/20260413_223034.json` | 23.945 | 3.281 | 3.300 | 0.000002 | 1.604 | 0.000002 | 0.997 | 0.872 | 0 | service_a |
| B downstream | medium_load | `results/manifests/medium_load/20260413_231052.json` | 11.728 | 3.204 | 3.300 | 0.000003 | 0.000010 | 1.386 | 0.235 | 1.000 | 0 | service_b |
| B downstream | high_load | `results/manifests/high_load/20260413_231417.json` | 11.782 | 6.748 | 6.800 | 0.000016 | 0.000002 | 3.160 | 0.490 | 0.999 | 0 | service_b |

Aggregate files:

- `results/aggregates/medium_load/20260413_221401.json`
- `results/aggregates/high_load/20260413_223034.json`
- `results/aggregates/medium_load/20260413_231052.json`
- `results/aggregates/high_load/20260413_231417.json`

## Interpretation For Paper

Scenario A demonstrates an upstream bottleneck caused by blocking/sequential dependency. With two sequential calls to `service_b`, each `service_a` request holds a `service_a` worker while waiting for downstream work to complete. Under `high_load`, `service_a` becomes the dominant queueing point: mean `service_a` queue wait is `1.604s`, while `service_b` queue wait remains effectively zero. This happens despite `service_b` being substantially utilized (`0.872`), which shows that high downstream utilization alone is not sufficient evidence of a downstream queue bottleneck.

Scenario B demonstrates a downstream bottleneck caused by limited service capacity and increased service time. Increasing upstream concurrency (`gateway=160`, `service_a=160`) removes the upstream service as the first capacity limit, while reducing `service_b` concurrency to `4` and increasing its service time makes `service_b` the constrained station. In both `medium_load` and `high_load`, queue wait moves decisively to `service_b`: `1.386s` and `3.160s`, respectively, while `service_a` queue wait remains effectively zero. `service_b` utilization is approximately saturated (`~1.0`) and failures remain zero.

This pair of regimes is suitable for evaluating whether an LQN model or surrogate can capture a change in bottleneck location, not just a monotonic increase in load.

## Near Saturation Decision

No `near_saturation` run was executed for this contrast. The B scenario already shows a clear downstream bottleneck at both `medium_load` and `high_load` with zero failures. A stronger load would add risk of timeout artifacts without improving the core contrast.
