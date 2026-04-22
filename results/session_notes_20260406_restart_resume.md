# Session Resume Note

Date: 2026-04-06

## Goal

Rebalance the system so `service_b` becomes the dominant bottleneck for LQN-style experiments, without changing architecture unless configuration alone fails after two iterations.

## Final Active Preset Before Restart

Files:
- `.env`
- `.env.lqn_bottleneck`

Values:

```env
MAX_CONCURRENCY_GATEWAY=96
MAX_CONCURRENCY_A=40
MAX_CONCURRENCY_B=8

GATEWAY_LOCAL_PRE_CPU_MS=0.3
GATEWAY_LOCAL_PRE_IO_MS=0.1
GATEWAY_LOCAL_POST_CPU_MS=0.3
GATEWAY_LOCAL_POST_IO_MS=0.1

A_LOCAL_PRE_CPU_MS=1.2
A_LOCAL_PRE_IO_MS=0.4
A_LOCAL_POST_CPU_MS=0.4
A_LOCAL_POST_IO_MS=0.4

SERVICE_B_CPU_MS=20.0
SERVICE_B_IO_MS=100.0
```

## Verified Active Runtime Config

After `docker compose up -d --build`, `/debug/config` returned:

- gateway: `max_concurrency=96`, local work `0.3/0.1/0.3/0.1`
- service_a: `max_concurrency=40`, local work `1.2/0.4/0.4/0.4`
- service_b: `max_concurrency=8`, work `20.0 CPU ms`, `100.0 IO ms`

## Runs Performed In This Session

Baseline rerun after restart:
- `low_load`: `results/manifests/low_load/20260406_002705.json`

Iteration using old lighter `service_b` preset:
- `medium_load`: `results/manifests/medium_load/20260406_003047.json`
- `high_load`: `results/manifests/high_load/20260406_003439.json`

Final iteration using current preset:
- `medium_load`: `results/manifests/medium_load/20260406_003944.json`
- `high_load`: `results/manifests/high_load/20260406_004321.json`

Reference previous high-load run from earlier session:
- `results/manifests/high_load/20260406_000713.json`

## Final Comparison Summary

### Previous high_load (`20260406_000713`)

- throughput: `19.55`
- avg latency: `4.032s`
- p95 latency: `4.875s`
- gateway queue wait: `1.575s`
- service_a queue wait: `0.813s`
- service_b queue wait: `~0s`
- gateway util proxy: `1.000`
- service_a util proxy: `1.000`
- service_b util proxy: `0.186`
- failures: `0`

### New medium_load (`20260406_003944`)

- throughput: `48.24`
- avg latency: `0.628s`
- p95 latency: `0.975s`
- gateway queue wait: `~0s`
- service_a queue wait: `~0s`
- service_b queue wait: `~0s`
- gateway util proxy: `0.945`
- service_a util proxy: `0.942`
- service_b util proxy: `0.218`
- failures: `0`

### New high_load (`20260406_004321`)

- throughput: `48.24`
- avg latency: `1.596s`
- p95 latency: `2.425s`
- gateway queue wait: `~0s`
- service_a queue wait: `0.763s`
- service_b queue wait: `~0s`
- gateway util proxy: `2.406`
- service_a util proxy: `1.250`
- service_b util proxy: `0.218`
- failures: `0`

## Conclusion

Configuration-only rebalance was not sufficient after two iterations.

What happened:
- gateway queue was successfully reduced
- `service_b` local service time is high, but it still does not accumulate meaningful queue
- in the final high-load run, queueing moved to `service_a`, not `service_b`

Therefore:
- system is **not ready** for `near_saturation` or LQN calibration in the desired form
- next recommended step is the minimal architectural change discussed earlier:
  `service_a` should make **two sequential calls** to `service_b`

## Suggested Restart Prompt

Use this after restart:

```text
Ucitaj session note iz results/session_notes_20260406_restart_resume.md i nastavi odatle. Nemoj kretati od nule. Sledeci korak je minimalna arhitekturna izmena da service_a pravi dva sekvencijalna poziva ka service_b, pa onda ponovo medium_load i high_load, bez near_saturation.
```
