#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import random
import time
from datetime import UTC, datetime
from pathlib import Path

import psutil


class DummyLQNModel:
    name = "dummy_lqn"

    def predict(self, scenario: dict) -> dict:
        x = scenario.get("offered_load_rps", 1.0)
        return {"latency": 0.01 + 0.001 * x, "throughput": x * 0.95}


class DummySurrogateModel:
    name = "dummy_surrogate"

    def predict(self, scenario: dict) -> dict:
        x = scenario.get("offered_load_rps", 1.0)
        return {"latency": 0.009 + 0.0011 * x, "throughput": x * 0.97}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True)
    return parser.parse_args()


def load_dataset(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def benchmark_model(model, rows: list[dict], repeat_sizes: list[int]) -> list[dict]:
    process = psutil.Process()
    out = []
    for n in repeat_sizes:
        sample = [random.choice(rows) for _ in range(max(n, 1))]
        start_wall = time.perf_counter()
        start_cpu = time.process_time()
        peak_rss = process.memory_info().rss
        timings = []
        for row in sample:
            t0 = time.perf_counter()
            _ = model.predict(row)
            timings.append((time.perf_counter() - t0) * 1000.0)
            peak_rss = max(peak_rss, process.memory_info().rss)
        wall = time.perf_counter() - start_wall
        cpu = time.process_time() - start_cpu
        timings_sorted = sorted(timings)
        p95_idx = int(0.95 * (len(timings_sorted) - 1)) if timings_sorted else 0
        out.append(
            {
                "model_name": model.name,
                "timestamp": datetime.now(UTC).isoformat(),
                "hardware_info": os.uname().sysname,
                "number_of_scenarios": n,
                "wall_clock_time_seconds": wall,
                "cpu_time_seconds": cpu,
                "peak_rss_bytes": peak_rss,
                "scenarios_per_second": (n / wall) if wall > 0 else 0.0,
                "average_prediction_time_ms": sum(timings) / len(timings) if timings else 0.0,
                "p95_prediction_time_ms": timings_sorted[p95_idx] if timings_sorted else 0.0,
                "model_artifact_size_bytes": 0,
            }
        )
    return out


def main() -> None:
    args = parse_args()
    dataset = load_dataset(Path(args.dataset))
    if not dataset:
        raise SystemExit("Dataset is empty. Run build_dataset.py first.")

    outputs = []
    for model in (DummyLQNModel(), DummySurrogateModel()):
        outputs.extend(benchmark_model(model, dataset, [100, 1000, 10000]))

    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    out_path = Path("model_eval/outputs/benchmark_runs") / f"benchmark_{ts}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
