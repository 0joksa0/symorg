#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


def query(prom_url: str, promql: str) -> float:
    endpoint = f"{prom_url}/api/v1/query?query={quote(promql)}"
    with urlopen(endpoint, timeout=5) as response:  # noqa: S310
        payload = json.loads(response.read().decode("utf-8"))
    result = payload.get("data", {}).get("result", [])
    if not result:
        return 0.0
    value = result[0]["value"][1]
    try:
        return float(value)
    except ValueError:
        return 0.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--timestamp", required=True)
    parser.add_argument("--prom-url", default="http://localhost:9090")
    parser.add_argument("--window", default="1m")
    parser.add_argument("--max-concurrency-gateway", type=float, default=32.0)
    parser.add_argument("--max-concurrency-a", type=float, default=32.0)
    parser.add_argument("--max-concurrency-b", type=float, default=32.0)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    w = args.window
    prom = args.prom_url

    metrics = {
        "gateway_throughput": query(prom, f'sum(rate(http_requests_total{{service="gateway",route="/api/process",status_code=~"2.."}}[{w}]))'),
        "gateway_mean_latency": query(prom, f'sum(rate(http_request_duration_seconds_sum{{service="gateway",route="/api/process"}}[{w}])) / sum(rate(http_request_duration_seconds_count{{service="gateway",route="/api/process"}}[{w}]))'),
        "gateway_p95_latency": query(prom, f'histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{{service="gateway",route="/api/process"}}[{w}])))'),
        "gateway_mean_queue_wait": query(prom, f'sum(rate(request_queue_wait_seconds_sum{{service="gateway"}}[{w}])) / sum(rate(request_queue_wait_seconds_count{{service="gateway"}}[{w}]))'),
        "service_a_mean_queue_wait": query(prom, f'sum(rate(request_queue_wait_seconds_sum{{service="service_a"}}[{w}])) / sum(rate(request_queue_wait_seconds_count{{service="service_a"}}[{w}]))'),
        "service_b_mean_queue_wait": query(prom, f'sum(rate(request_queue_wait_seconds_sum{{service="service_b"}}[{w}])) / sum(rate(request_queue_wait_seconds_count{{service="service_b"}}[{w}]))'),
        "gateway_mean_local_service": query(prom, f'sum(rate(local_service_time_seconds_sum{{service="gateway"}}[{w}])) / sum(rate(local_service_time_seconds_count{{service="gateway"}}[{w}]))'),
        "service_a_mean_local_service": query(prom, f'sum(rate(local_service_time_seconds_sum{{service="service_a"}}[{w}])) / sum(rate(local_service_time_seconds_count{{service="service_a"}}[{w}]))'),
        "service_b_mean_local_service": query(prom, f'sum(rate(local_service_time_seconds_sum{{service="service_b"}}[{w}])) / sum(rate(local_service_time_seconds_count{{service="service_b"}}[{w}]))'),
        "a_to_b_mean_downstream": query(prom, f'sum(rate(downstream_call_duration_seconds_sum{{caller="service_a",callee="service_b"}}[{w}])) / sum(rate(downstream_call_duration_seconds_count{{caller="service_a",callee="service_b"}}[{w}]))'),
        "gateway_utilization_proxy": query(prom, f'rate(worker_busy_seconds_total{{service="gateway"}}[{w}])') / args.max_concurrency_gateway,
        "service_a_utilization_proxy": query(prom, f'rate(worker_busy_seconds_total{{service="service_a"}}[{w}])') / args.max_concurrency_a,
        "service_b_utilization_proxy": query(prom, f'rate(worker_busy_seconds_total{{service="service_b"}}[{w}])') / args.max_concurrency_b,
        "service_a_mean_cpu_percent": query(prom, f'avg_over_time(process_cpu_percent{{service="service_a"}}[{w}])'),
        "service_b_peak_rss_bytes": query(prom, f'max_over_time(process_resident_memory_bytes{{service="service_b"}}[{w}])'),
    }

    out_dir = Path("results/aggregates") / args.scenario
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{args.timestamp}.json"
    out_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
