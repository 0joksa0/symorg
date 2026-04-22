from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "bottleneck_summary.py"
spec = importlib.util.spec_from_file_location("bottleneck_summary", MODULE_PATH)
bottleneck_summary = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(bottleneck_summary)


class BottleneckSummaryTests(unittest.TestCase):
    def test_classifies_service_a_bottleneck_from_queue_and_utilization(self) -> None:
        bottleneck, _ = bottleneck_summary.classify_bottleneck(
            {
                "gateway_mean_queue_wait": 0.0,
                "service_a_mean_queue_wait": 1.6,
                "service_b_mean_queue_wait": 0.001,
                "service_a_utilization_proxy": 0.99,
                "service_b_utilization_proxy": 0.87,
            }
        )

        self.assertEqual(bottleneck, "service_a")

    def test_classifies_service_b_bottleneck_from_queue_and_utilization(self) -> None:
        bottleneck, _ = bottleneck_summary.classify_bottleneck(
            {
                "gateway_mean_queue_wait": 0.0,
                "service_a_mean_queue_wait": 0.01,
                "service_b_mean_queue_wait": 1.2,
                "service_a_utilization_proxy": 0.70,
                "service_b_utilization_proxy": 0.98,
            }
        )

        self.assertEqual(bottleneck, "service_b")

    def test_reads_locust_percentiles_from_aggregated_row(self) -> None:
        with TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "stats.csv"
            path.write_text(
                "Type,Name,Request Count,Failure Count,Average Response Time,95%\n"
                "POST,/api/process,1,0,1000,1100\n"
                ",Aggregated,2,1,2000,3300\n",
                encoding="utf-8",
            )

            stats = bottleneck_summary.locust_stats(path)

        self.assertEqual(stats["failures"], 1)
        self.assertEqual(stats["p95_latency"], 3.3)
