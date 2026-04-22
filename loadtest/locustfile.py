from __future__ import annotations

import os
import random
from datetime import UTC, datetime

from locust import HttpUser, LoadTestShape, between, task


SCENARIO_DEFAULTS = {
    "low_load": {"users": 10, "spawn_rate": 2, "run_time": "2m", "wait_min": 0.3, "wait_max": 0.8},
    "medium_load": {"users": 40, "spawn_rate": 8, "run_time": "3m", "wait_min": 0.1, "wait_max": 0.3},
    "high_load": {"users": 80, "spawn_rate": 20, "run_time": "3m", "wait_min": 0.02, "wait_max": 0.1},
    "near_saturation": {"users": 120, "spawn_rate": 25, "run_time": "4m", "wait_min": 0.0, "wait_max": 0.03},
    "burst": {"users": 100, "spawn_rate": 50, "run_time": "2m", "wait_min": 0.0, "wait_max": 0.02},
    "step_up": {"users": 120, "spawn_rate": 10, "run_time": "4m", "wait_min": 0.05, "wait_max": 0.2},
}


def env_float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


class GatewayUser(HttpUser):
    scenario = os.getenv("SCENARIO", "low_load")
    defaults = SCENARIO_DEFAULTS.get(scenario, SCENARIO_DEFAULTS["low_load"])
    wait_time = between(
        env_float("WAIT_MIN", defaults["wait_min"]),
        env_float("WAIT_MAX", defaults["wait_max"]),
    )

    @task
    def process(self) -> None:
        scenario_tag = os.getenv("SCENARIO_TAG", self.scenario)
        experiment_id = os.getenv("EXPERIMENT_ID", f"exp_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}")
        run_id = os.getenv("RUN_ID", f"run_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}")
        payload = {
            "request_size": 1,
            "work_units": float(os.getenv("WORK_UNITS", "1.0")),
            "jitter": os.getenv("JITTER", "false").lower() == "true",
            "scenario_tag": scenario_tag,
            "experiment_id": experiment_id,
            "load_profile": os.getenv("LOAD_PROFILE", self.scenario),
            "run_id": run_id,
        }
        headers = {"X-Request-ID": f"locust-{random.randint(100000, 999999)}"}
        self.client.post("/api/process", json=payload, headers=headers, name="/api/process")


if os.getenv("SCENARIO", "low_load") == "step_up":
    class ScenarioShape(LoadTestShape):
        def tick(self):
            run_time = self.get_run_time()
            if run_time < 60:
                return 20, 10
            if run_time < 120:
                return 50, 10
            if run_time < 180:
                return 90, 10
            if run_time < 240:
                return 120, 10
            return None
