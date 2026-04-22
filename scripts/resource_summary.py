#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


SERVICES = ["gateway", "service_a", "service_b"]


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
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    w = args.window
    payload = {}
    for service in SERVICES:
        payload[service] = {
            "mean_cpu_percent": query(args.prom_url, f'avg_over_time(process_cpu_percent{{service="{service}"}}[{w}])'),
            "max_cpu_percent": query(args.prom_url, f'max_over_time(process_cpu_percent{{service="{service}"}}[{w}])'),
            "mean_rss_bytes": query(args.prom_url, f'avg_over_time(process_resident_memory_bytes{{service="{service}"}}[{w}])'),
            "max_rss_bytes": query(args.prom_url, f'max_over_time(process_resident_memory_bytes{{service="{service}"}}[{w}])'),
            "mean_threads": query(args.prom_url, f'avg_over_time(process_num_threads{{service="{service}"}}[{w}])'),
            "max_threads": query(args.prom_url, f'max_over_time(process_num_threads{{service="{service}"}}[{w}])'),
        }

    out_dir = Path("results/aggregates") / args.scenario
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{args.timestamp}_resource_summary.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
