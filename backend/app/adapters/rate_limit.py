from collections import deque
from threading import Lock
import time


class MemoryRateLimiter:
    def __init__(self, max_clients: int = 10_000) -> None:
        self.max_clients = max_clients
        self._timestamps: dict[tuple[str, str], deque[float]] = {}
        self._lock = Lock()

    def check(self, client_id: str, bucket: str, limit: int, window_seconds: int) -> int | None:
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (client_id, bucket)
        with self._lock:
            if key not in self._timestamps and len(self._timestamps) >= self.max_clients:
                stale = [item for item, values in self._timestamps.items() if not values or values[-1] <= cutoff]
                for item in stale:
                    self._timestamps.pop(item, None)
                if len(self._timestamps) >= self.max_clients:
                    return window_seconds
            timestamps = self._timestamps.setdefault(key, deque())
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= limit:
                return max(1, int(timestamps[0] + window_seconds - now))
            timestamps.append(now)
        return None

    def readiness(self) -> tuple[bool, str]:
        return True, "memory"


class RedisRateLimiter:
    _SCRIPT = """
    local count = redis.call('INCR', KEYS[1])
    if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
    local ttl = redis.call('TTL', KEYS[1])
    return {count, ttl}
    """

    def __init__(self, redis_url: str, socket_timeout: float = 2.0) -> None:
        try:
            from redis import Redis
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("Install requirements-production.txt for Redis support") from exc
        self.client = Redis.from_url(redis_url, socket_timeout=socket_timeout, decode_responses=True)

    def check(self, client_id: str, bucket: str, limit: int, window_seconds: int) -> int | None:
        count, ttl = self.client.eval(
            self._SCRIPT, 1, f"repo-study:rate:{bucket}:{client_id}", window_seconds
        )
        return max(1, int(ttl)) if int(count) > limit else None

    def readiness(self) -> tuple[bool, str]:
        try:
            return (bool(self.client.ping()), "redis")
        except Exception as exc:  # pragma: no cover - integration boundary
            return False, type(exc).__name__
