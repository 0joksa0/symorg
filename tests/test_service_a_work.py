from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "service_a")]


class ServiceAWorkTests(unittest.IsolatedAsyncioTestCase):
    async def test_work_makes_two_sequential_service_b_calls(self) -> None:
        try:
            from app.schemas import WorkRequest
            import app.main as service_a_main
        except ModuleNotFoundError as exc:
            if exc.name in {"fastapi", "httpx", "prometheus_client", "pydantic"}:
                self.skipTest(f"service_a dependency is not installed locally: {exc.name}")
            raise

        calls: list[int] = []

        async def fake_run_cpu_and_io(*_args: object, **_kwargs: object) -> float:
            return 1.0

        async def fake_call_service_b(**_kwargs: object) -> tuple[dict[str, float], float]:
            calls.append(len(calls) + 1)
            await asyncio.sleep(0)
            call_number = calls[-1]
            return {"service_b_total_ms": float(call_number)}, float(call_number * 10)

        original_run_cpu_and_io = service_a_main.run_cpu_and_io
        original_call_service_b = service_a_main.call_service_b
        service_a_main.run_cpu_and_io = fake_run_cpu_and_io
        service_a_main.call_service_b = fake_call_service_b
        try:
            response = await service_a_main.work(
                WorkRequest(),
                SimpleNamespace(method="POST"),
                x_request_id="req-test",
            )
        finally:
            service_a_main.run_cpu_and_io = original_run_cpu_and_io
            service_a_main.call_service_b = original_call_service_b

        self.assertEqual(calls, [1, 2])
        self.assertEqual(response["service_a_downstream_ms"], 30.0)
        self.assertEqual(
            response["service_b_calls"],
            [{"service_b_total_ms": 1.0}, {"service_b_total_ms": 2.0}],
        )
        self.assertEqual(
            response["service_b"],
            {
                "service_b_visit_count": 2,
                "service_b_queue_wait_ms": 0.0,
                "service_b_service_ms": 0.0,
                "service_b_total_ms": 3.0,
            },
        )
