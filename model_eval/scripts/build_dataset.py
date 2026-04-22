#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
OUT = ROOT / "model_eval" / "data" / "processed" / "dataset.jsonl"


def read_locust_rps(stats_file: Path) -> float:
    if not stats_file.exists():
        return 0.0
    with stats_file.open("r", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            if row.get("Name") == "/api/process":
                try:
                    return float(row.get("Requests/s", "0") or 0)
                except ValueError:
                    return 0.0
    return 0.0


def main() -> None:
    rows = []
    for agg_file in sorted((RESULTS / "aggregates").glob("*/*.json")):
        if agg_file.name.endswith("_resource_summary.json"):
            continue
        scenario = agg_file.parent.name
        ts = agg_file.stem
        agg = json.loads(agg_file.read_text(encoding="utf-8"))

        resource_file = agg_file.with_name(f"{ts}_resource_summary.json")
        resource = json.loads(resource_file.read_text(encoding="utf-8")) if resource_file.exists() else {}

        locust_file = RESULTS / "locust" / scenario / f"{ts}_stats.csv"
        locust_rps = read_locust_rps(locust_file)

        row = {
            "scenario_tag": scenario,
            "offered_load_rps": locust_rps,
            "gateway_max_concurrency": 32,
            "service_a_max_concurrency": 32,
            "service_b_max_concurrency": 32,
            "gateway_local_cpu_io": [2.0, 1.0, 1.0, 1.0],
            "service_a_local_cpu_io": [2.0, 1.0, 1.0, 1.0],
            "service_b_cpu_io": [4.0, 2.0],
            "mean_process_cpu_percent": {
                "gateway": resource.get("gateway", {}).get("mean_cpu_percent", 0.0),
                "service_a": resource.get("service_a", {}).get("mean_cpu_percent", 0.0),
                "service_b": resource.get("service_b", {}).get("mean_cpu_percent", 0.0),
            },
            "mean_rss_bytes": {
                "gateway": resource.get("gateway", {}).get("mean_rss_bytes", 0.0),
                "service_a": resource.get("service_a", {}).get("mean_rss_bytes", 0.0),
                "service_b": resource.get("service_b", {}).get("mean_rss_bytes", 0.0),
            },
            "visit_ratio_a_to_b": 1.0,
            "timeouts": {"gateway": 3.0, "service_a": 3.0},
            "targets": {
                "mean_gateway_latency": agg.get("gateway_mean_latency", 0.0),
                "p95_gateway_latency": agg.get("gateway_p95_latency", 0.0),
                "mean_service_a_latency": 0.0,
                "mean_service_b_latency": 0.0,
                "mean_queue_wait": {
                    "gateway": agg.get("gateway_mean_queue_wait", 0.0),
                    "service_a": agg.get("service_a_mean_queue_wait", 0.0),
                    "service_b": agg.get("service_b_mean_queue_wait", 0.0),
                },
                "throughput": {
                    "gateway": agg.get("gateway_throughput", 0.0),
                    "service_a": agg.get("gateway_throughput", 0.0),
                    "service_b": agg.get("gateway_throughput", 0.0),
                },
                "utilization_proxy": {
                    "gateway": agg.get("gateway_utilization_proxy", 0.0),
                    "service_a": agg.get("service_a_utilization_proxy", 0.0),
                    "service_b": agg.get("service_b_utilization_proxy", 0.0),
                },
                "error_rate": 0.0,
            },
        }
        rows.append(row)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fp:
        for row in rows:
            fp.write(json.dumps(row, ensure_ascii=True) + "\n")

    print(f"Wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
