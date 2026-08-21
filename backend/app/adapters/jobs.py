from __future__ import annotations

from collections.abc import Callable
import json
from typing import Any, TypeVar

T = TypeVar("T")
_SECRET_MARKERS = ("api_key", "authorization", "token", "secret", "password")


class InlineJobExecutor:
    def execute(self, job_id: str, operation: str, task: Callable[[], T]) -> T:
        return task()

    def readiness(self) -> tuple[bool, str]:
        return True, "inline"


class RedisJobExecutor:
    """Durable metadata queue. Secret-bearing work must use an ephemeral handoff."""

    def __init__(self, redis_url: str, socket_timeout: float = 2.0) -> None:
        try:
            from redis import Redis
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install requirements-production.txt for worker support") from exc
        self.client = Redis.from_url(redis_url, socket_timeout=socket_timeout, decode_responses=True)

    @staticmethod
    def _validate_payload(payload: dict[str, Any]) -> None:
        keys = {str(key).lower() for key in payload}
        if any(any(marker in key for marker in _SECRET_MARKERS) for key in keys):
            raise ValueError("Job payloads must not contain credentials or tokens")

    def enqueue(self, job_id: str, operation: str, payload: dict[str, Any]) -> None:
        self._validate_payload(payload)
        self.client.lpush("repo-study:jobs", json.dumps({"job_id": job_id, "operation": operation, "payload": payload}))

    def execute(self, job_id: str, operation: str, task: Callable[[], T]) -> T:
        raise RuntimeError("Redis jobs must be submitted as serializable, secret-free operations")

    def readiness(self) -> tuple[bool, str]:
        try:
            return bool(self.client.ping()), "redis-worker"
        except Exception as exc:  # pragma: no cover
            return False, type(exc).__name__
