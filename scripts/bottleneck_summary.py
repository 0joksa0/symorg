#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


QUEUE_DOMINANCE_RATIO = 3.0
QUEUE_FLOOR_SECONDS = 0.05
UTIL_FLOOR = 0.75


def classify_bottleneck(metrics: dict[str, float]) -> tuple[str, str]:
    a_queue = metrics.get("service_a_mean_queue_wait", 0.0)
    b_queue = metrics.get("service_b_mean_queue_wait", 0.0)
    gateway_queue = metrics.get("gateway_mean_queue_wait", 0.0)
    a_util = metrics.get("service_a_utilization_proxy", 0.0)
    b_util = metrics.get("service_b_utilization_proxy", 0.0)

    if a_queue >= QUEUE_FLOOR_SECONDS and a_queue >= max(b_queue, gateway_queue) * QUEUE_DOMINANCE_RATIO and a_util >= UTIL_FLOOR:
        return "service_a", "service_a has the dominant queue wait while its utilization proxy is high."
    if b_queue >= QUEUE_FLOOR_SECONDS and b_queue >= max(a_queue, gateway_queue) * QUEUE_DOMINANCE_RATIO and b_util >= UTIL_FLOOR:
        return "service_b", "service_b has the dominant queue wait while its utilization proxy is high."
    if gateway_queue >= QUEUE_FLOOR_SECONDS and gateway_queue >= max(a_queue, b_queue) * QUEUE_DOMINANCE_RATIO:
        return "gateway", "gateway has the dominant queue wait."
    if max(a_queue, b_queue, gateway_queue) < QUEUE_FLOOR_SECONDS:
        return "none", "no service has meaningful queue wait."
    return "mixed", "queue wait is not dominated by a single service under the configured threshold."


def locust_stats(stats_path: Path) -> dict[str, float | int]:
    with stats_path.open(newline="", encoding="utf-8") as fp:
        for row in csv.DictReader(fp):
            if row.get("Name") == "Aggregated":
                return {
                    "failures": int(float(row.get("Failure Count", "0") or 0)),
                    "p95_latency": float(row.get("95%", "0") or 0) / 1000.0,
                }
    return {"failures": 0, "p95_latency": 0.0}


def summarize_run(aggregate_path: Path, locust_stats_path: Path | None = None) -> dict[str, object]:
    metrics = json.loads(aggregate_path.read_text(encoding="utf-8"))
    bottleneck, conclusion = classify_bottleneck(metrics)
    locust = locust_stats(locust_stats_path) if locust_stats_path else None
    return {
        "aggregate_file": str(aggregate_path),
        "throughput": metrics.get("gateway_throughput", 0.0),
        "avg_latency": metrics.get("gateway_mean_latency", 0.0),
        "p95_latency": locust["p95_latency"] if locust else metrics.get("gateway_p95_latency", 0.0),
        "prometheus_p95_latency": metrics.get("gateway_p95_latency", 0.0),
        "gateway_mean_queue_wait": metrics.get("gateway_mean_queue_wait", 0.0),
        "service_a_mean_queue_wait": metrics.get("service_a_mean_queue_wait", 0.0),
        "service_b_mean_queue_wait": metrics.get("service_b_mean_queue_wait", 0.0),
        "service_a_utilization_proxy": metrics.get("service_a_utilization_proxy", 0.0),
        "service_b_utilization_proxy": metrics.get("service_b_utilization_proxy", 0.0),
        "failures": locust["failures"] if locust else None,
        "dominant_bottleneck": bottleneck,
        "conclusion": conclusion,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--aggregate", required=True, type=Path)
    parser.add_argument("--locust-stats", type=Path)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = summarize_run(args.aggregate, args.locust_stats)
    payload = json.dumps(summary, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
        print(str(args.output))
    else:
        print(payload)


if __name__ == "__main__":
    main()
