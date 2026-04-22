"""General helpers."""

from __future__ import annotations

import os
import socket
import uuid
from datetime import UTC, datetime


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def get_hostname() -> str:
    return socket.gethostname()


def get_request_id(header_value: str | None) -> str:
    return header_value or str(uuid.uuid4())


def bool_from_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}
