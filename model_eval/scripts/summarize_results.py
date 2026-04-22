#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
from pathlib import Path


def main() -> None:
    in_dir = Path("model_eval/outputs/benchmark_runs")
    files = sorted(in_dir.glob("benchmark_*.json"))
    if not files:
        raise SystemExit("No benchmark outputs found.")

    rows = []
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows.extend(payload)

    out_path = Path("model_eval/outputs/tables/benchmark_summary.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "model_name",
        "timestamp",
        "number_of_scenarios",
        "wall_clock_time_seconds",
        "cpu_time_seconds",
        "peak_rss_bytes",
        "scenarios_per_second",
        "average_prediction_time_ms",
        "p95_prediction_time_ms",
        "model_artifact_size_bytes",
    ]

    with out_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fieldnames})

    print(str(out_path))


if __name__ == "__main__":
    main()
