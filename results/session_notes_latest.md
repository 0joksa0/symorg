# Latest Session Handoff

Date: 2026-04-14

## Where We Stopped

We completed the bottleneck contrast experiment needed for the paper.

Main paper-ready summary:

- `results/bottleneck_contrast_summary_20260414.md`

Detailed session note:

- `results/session_notes_20260414_bottleneck_contrast.md`

## Main Result

The experiment now has a clear contrast between two regimes:

1. Scenario A: upstream bottleneck due to blocking/sequential dependency
   - useful run: `results/manifests/high_load/20260413_223034.json`
   - dominant bottleneck: `service_a`
   - key signal: `service_a` queue wait `1.604s`, `service_b` queue wait approximately `0s`

2. Scenario B: downstream bottleneck due to limited service capacity / increased service time
   - useful runs:
     - `results/manifests/medium_load/20260413_231052.json`
     - `results/manifests/high_load/20260413_231417.json`
   - dominant bottleneck: `service_b`
   - key signal:
     - medium: `service_b` queue wait `1.386s`, `service_a` queue wait approximately `0s`
     - high: `service_b` queue wait `3.160s`, `service_a` queue wait approximately `0s`

## Presets

- Scenario A preset: `.env.scenario_a_upstream_bottleneck`
- Scenario B preset: `.env.scenario_b_downstream_bottleneck`

Gateway host port `8000` was occupied by another workspace, so this project uses:

- `docker-compose.no-host-gateway.yml`
- gateway host URL: `http://localhost:18000`
- internal compose URL remains: `http://gateway:8000`

## Next Good Step

Use `results/bottleneck_contrast_summary_20260414.md` as the source for the Results/Discussion text.

If continuing experiments, avoid `near_saturation` unless there is a new reason. The B bottleneck is already clear under `medium_load` and `high_load` with zero failures.
