#!/usr/bin/env bash
set -euo pipefail

SCENARIO="${1:-low_load}"
TS="$(date -u +%Y%m%d_%H%M%S)"
EXPERIMENT_ID="exp_${SCENARIO}_${TS}"
START_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

case "$SCENARIO" in
  low_load)
    USERS=10; SPAWN=2; RUN_TIME="120s"; WAIT_MIN=0.3; WAIT_MAX=0.8;;
  medium_load)
    USERS=40; SPAWN=8; RUN_TIME="180s"; WAIT_MIN=0.1; WAIT_MAX=0.3;;
  high_load)
    USERS=80; SPAWN=20; RUN_TIME="180s"; WAIT_MIN=0.02; WAIT_MAX=0.1;;
  near_saturation)
    USERS=120; SPAWN=25; RUN_TIME="240s"; WAIT_MIN=0.0; WAIT_MAX=0.03;;
  burst)
    USERS=100; SPAWN=50; RUN_TIME="120s"; WAIT_MIN=0.0; WAIT_MAX=0.02;;
  step_up)
    USERS=120; SPAWN=10; RUN_TIME="240s"; WAIT_MIN=0.05; WAIT_MAX=0.2;;
  *)
    echo "Unknown scenario: $SCENARIO"
    exit 1
    ;;
esac

mkdir -p "results/locust/${SCENARIO}" "results/manifests/${SCENARIO}" "results/aggregates/${SCENARIO}" "results/traces/${SCENARIO}"
CSV_PREFIX="/results/locust/${SCENARIO}/${TS}"

export SCENARIO_START_TIME="$START_TIME"


docker compose run --rm \
  -e SCENARIO="$SCENARIO" \
  -e SCENARIO_TAG="$SCENARIO" \
  -e EXPERIMENT_ID="$EXPERIMENT_ID" \
  -e RUN_ID="$TS" \
  -e LOAD_PROFILE="$SCENARIO" \
  -e WAIT_MIN="$WAIT_MIN" \
  -e WAIT_MAX="$WAIT_MAX" \
  locust \
  -f /mnt/locust/locustfile.py \
  --host=http://gateway:8000 \
  --headless \
  -u "$USERS" \
  -r "$SPAWN" \
  --run-time "$RUN_TIME" \
  --csv "$CSV_PREFIX" \
  --csv-full-history

AGG_FILE="$(python3 scripts/export_aggregates.py \
  --scenario "$SCENARIO" \
  --timestamp "$TS" \
  --max-concurrency-gateway "${MAX_CONCURRENCY_GATEWAY:-32}" \
  --max-concurrency-a "${MAX_CONCURRENCY_A:-32}" \
  --max-concurrency-b "${MAX_CONCURRENCY_B:-32}")"

RES_FILE="$(python3 scripts/resource_summary.py --scenario "$SCENARIO" --timestamp "$TS")"

python3 scripts/create_manifest.py \
  --scenario "$SCENARIO" \
  --timestamp "$TS" \
  --experiment-id "$EXPERIMENT_ID" \
  --users "$USERS" \
  --spawn-rate "$SPAWN" \
  --run-time "$RUN_TIME" \
  --locust-prefix "results/locust/${SCENARIO}/${TS}" \
  --aggregate-file "$AGG_FILE" \
  --resource-file "$RES_FILE"

echo "Scenario complete: $SCENARIO ($TS)"
