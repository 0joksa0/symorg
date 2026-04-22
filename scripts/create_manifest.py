#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import urlopen


def get_json(url: str) -> dict:
    with urlopen(url, timeout=2) as resp:  # noqa: S310
        return json.loads(resp.read().decode("utf-8"))


def git_hash() -> str | None:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL)
        return out.decode("utf-8").strip()
    except Exception:
        return None


def docker_images() -> list[str]:
    try:
        out = subprocess.check_output(["docker", "compose", "images"], stderr=subprocess.DEVNULL)
        lines = out.decode("utf-8").splitlines()[1:]
        return [line.strip() for line in lines if line.strip()]
    except Exception:
        return []


def service_debug_urls(environ: dict[str, str] | None = None) -> dict[str, str]:
    env = environ if environ is not None else os.environ
    gateway_port = env.get("GATEWAY_HOST_PORT", "8000")
    return {
        "gateway": f"http://localhost:{gateway_port}/debug/config",
        "service_a": "http://localhost:8001/debug/config",
        "service_b": "http://localhost:8002/debug/config",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--timestamp", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--users", required=True)
    parser.add_argument("--spawn-rate", required=True)
    parser.add_argument("--run-time", required=True)
    parser.add_argument("--locust-prefix", required=True)
    parser.add_argument("--aggregate-file", required=False, default="")
    parser.add_argument("--resource-file", required=False, default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    start_time = os.getenv("SCENARIO_START_TIME", datetime.now(UTC).isoformat())
    end_time = datetime.now(UTC).isoformat()

    env_snapshot = {
        k: v
        for k, v in os.environ.items()
        if k.startswith("MAX_CONCURRENCY")
        or k.endswith("_CPU_MS")
        or k.endswith("_IO_MS")
        or k.endswith("_TIMEOUT_SECONDS")
        or k in {"TRACE_EXPORT_ENABLED", "RESOURCE_SAMPLE_INTERVAL_SECONDS"}
    }

    service_configs = {}
    for svc, url in service_debug_urls().items():
        try:
            service_configs[svc] = get_json(url)
        except Exception:
            service_configs[svc] = {"error": "unavailable"}

    scenario = args.scenario
    traces_root = Path("results/traces") / scenario
    trace_files = sorted(str(p) for p in traces_root.glob("*.jsonl")) if traces_root.exists() else []

    locust_prefix = Path(args.locust_prefix)
    csv_files = [
        str(locust_prefix.parent / f"{locust_prefix.name}_stats.csv"),
        str(locust_prefix.parent / f"{locust_prefix.name}_stats_history.csv"),
        str(locust_prefix.parent / f"{locust_prefix.name}_failures.csv"),
    ]

    manifest = {
        "experiment_id": args.experiment_id,
        "scenario_tag": scenario,
        "start_time": start_time,
        "end_time": end_time,
        "git_commit_hash": git_hash(),
        "docker_image_tags": docker_images(),
        "env_parameters": env_snapshot,
        "service_debug_configs": service_configs,
        "locust_parameters": {
            "users": int(args.users),
            "spawn_rate": float(args.spawn_rate),
            "run_time": args.run_time,
            "target_host": "http://gateway:8000",
        },
        "output_files": {
            "locust_csv": csv_files,
            "trace_exports": trace_files,
            "aggregate_file": args.aggregate_file,
            "resource_summary_file": args.resource_file,
        },
    }

    out_dir = Path("results/manifests") / scenario
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{args.timestamp}.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
