from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path


class TraceExporter:
    def __init__(self, enabled: bool, root_dir: str) -> None:
        self._enabled = enabled
        self._root = Path(root_dir)
        self._lock = asyncio.Lock()
        self._opened_files: dict[str, Path] = {}

    async def export(self, scenario_tag: str, trace_payload: dict) -> str | None:
        if not self._enabled:
            return None
        async with self._lock:
            path = self._opened_files.get(scenario_tag)
            if path is None:
                ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
                scenario_dir = self._root / scenario_tag
                scenario_dir.mkdir(parents=True, exist_ok=True)
                path = scenario_dir / f"{ts}.jsonl"
                self._opened_files[scenario_tag] = path
            with path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(trace_payload, ensure_ascii=True) + "\n")
            return str(path)
