"""Synthetic CPU/IO workload helpers."""

from __future__ import annotations

import asyncio
import math
import random
import time


def _ms_to_seconds(ms: float) -> float:
    return max(ms, 0.0) / 1000.0


def apply_jitter(base_ms: float, enabled: bool) -> float:
    if not enabled:
        return base_ms
    factor = random.uniform(0.9, 1.1)
    return max(base_ms * factor, 0.0)


def cpu_like_work(target_ms: float) -> None:
    target_seconds = _ms_to_seconds(target_ms)
    start = time.perf_counter()
    acc = 0.0
    i = 1.0
    while (time.perf_counter() - start) < target_seconds:
        acc += math.sqrt(i) * math.sin(i)
        i += 1.0
        if i > 1000:
            i = 1.0
    if acc == float("inf"):
        raise RuntimeError("unreachable")


async def io_like_work(target_ms: float) -> None:
    if target_ms <= 0:
        return
    await asyncio.sleep(_ms_to_seconds(target_ms))


async def run_cpu_and_io(cpu_ms: float, io_ms: float, jitter: bool = False, work_units: float = 1.0) -> float:
    scaled_cpu = apply_jitter(cpu_ms * work_units, jitter)
    scaled_io = apply_jitter(io_ms * work_units, jitter)
    started = time.perf_counter()
    cpu_like_work(scaled_cpu)
    await io_like_work(scaled_io)
    return (time.perf_counter() - started) * 1000.0
