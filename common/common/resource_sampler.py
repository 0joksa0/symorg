"""Background process resource sampler."""

from __future__ import annotations

import asyncio
import time

import psutil

from .metrics import ServiceMetrics


class ResourceSampler:
    def __init__(self, service: str, metrics: ServiceMetrics, interval_seconds: float = 1.0) -> None:
        self._service = service
        self._metrics = metrics
        self._interval = max(interval_seconds, 0.25)
        self._process = psutil.Process()
        self._started = time.perf_counter()
        self._task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        self._process.cpu_percent(interval=None)
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _loop(self) -> None:
        while self._running:
            service_label = {"service": self._service}
            cpu_pct = self._process.cpu_percent(interval=None)
            mem = self._process.memory_info()
            self._metrics.process_cpu_percent.labels(**service_label).set(cpu_pct)
            self._metrics.process_resident_memory_bytes.labels(**service_label).set(mem.rss)
            self._metrics.process_virtual_memory_bytes.labels(**service_label).set(mem.vms)
            self._metrics.process_num_threads.labels(**service_label).set(self._process.num_threads())
            if hasattr(self._process, "num_fds"):
                self._metrics.process_open_fds.labels(**service_label).set(self._process.num_fds())
            else:
                self._metrics.process_open_fds.labels(**service_label).set(0)
            uptime = time.perf_counter() - self._started
            self._metrics.process_uptime_seconds.labels(**service_label).set(uptime)
            await asyncio.sleep(self._interval)
