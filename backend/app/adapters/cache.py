from __future__ import annotations

import json
from threading import Lock
import time
from typing import Any


class MemoryCache:
    def __init__(self) -> None:
        self._items: dict[str, tuple[float, Any]] = {}
        self._lock = Lock()

    def get(self, key: str) -> Any | None:
        with self._lock:
            item = self._items.get(key)
            if item is None or item[0] <= time.monotonic():
                self._items.pop(key, None)
                return None
            return item[1]

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        with self._lock:
            self._items[key] = (time.monotonic() + ttl_seconds, value)

    def delete(self, key: str) -> None:
        with self._lock:
            self._items.pop(key, None)

    def readiness(self) -> tuple[bool, str]:
        return True, "memory"


class RedisCache:
    def __init__(self, redis_url: str, socket_timeout: float = 2.0) -> None:
        try:
            from redis import Redis
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("Install requirements-production.txt for Redis support") from exc
        self.client = Redis.from_url(redis_url, socket_timeout=socket_timeout, decode_responses=True)

    def get(self, key: str) -> Any | None:
        value = self.client.get(f"repo-study:cache:{key}")
        return json.loads(value) if value is not None else None

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self.client.setex(f"repo-study:cache:{key}", ttl_seconds, json.dumps(value))

    def delete(self, key: str) -> None:
        self.client.delete(f"repo-study:cache:{key}")

    def readiness(self) -> tuple[bool, str]:
        try:
            return bool(self.client.ping()), "redis"
        except Exception as exc:  # pragma: no cover
            return False, type(exc).__name__
