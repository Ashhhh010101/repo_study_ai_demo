from functools import lru_cache

from app.adapters.rate_limit import MemoryRateLimiter, RedisRateLimiter
from app.core.config import Settings, get_settings
from app.core.ports import Cache, JobExecutor, RateLimiter, RepositoryStorage, Retriever, Telemetry


class Container:
    """Composition root: infrastructure choices are kept out of business logic."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._rate_limiter: RateLimiter | None = None
        self._storage: RepositoryStorage | None = None
        self._retriever: Retriever | None = None
        self._cache: Cache | None = None
        self._job_executor: JobExecutor | None = None
        self._telemetry: Telemetry | None = None

    def rate_limiter(self) -> RateLimiter:
        if self._rate_limiter is None:
            if self.settings.rate_limiter_backend == "redis":
                self._rate_limiter = RedisRateLimiter(
                    self.settings.redis_url or "", self.settings.redis_socket_timeout_seconds
                )
            else:
                self._rate_limiter = MemoryRateLimiter(self.settings.rate_limit_max_clients)
        return self._rate_limiter

    def storage(self) -> RepositoryStorage:
        if self._storage is None:
            if self.settings.storage_backend == "s3":
                from app.adapters.storage import S3RepositoryStorage

                self._storage = S3RepositoryStorage(self.settings)
            else:
                from app.storage.local_repo_store import LocalRepoStore

                self._storage = LocalRepoStore()
        return self._storage

    def cache(self) -> Cache:
        if self._cache is None:
            from app.adapters.cache import MemoryCache, RedisCache

            self._cache = (
                RedisCache(self.settings.redis_url or "", self.settings.redis_socket_timeout_seconds)
                if self.settings.cache_backend == "redis"
                else MemoryCache()
            )
        return self._cache

    def retriever(self) -> Retriever:
        if self._retriever is None:
            from app.adapters.retrieval import create_retriever

            self._retriever = create_retriever(self.settings)
        return self._retriever

    def job_executor(self) -> JobExecutor:
        if self._job_executor is None:
            from app.adapters.jobs import InlineJobExecutor, RedisJobExecutor

            self._job_executor = (
                RedisJobExecutor(self.settings.redis_url or "", self.settings.redis_socket_timeout_seconds)
                if self.settings.job_backend == "worker"
                else InlineJobExecutor()
            )
        return self._job_executor

    def telemetry(self) -> Telemetry:
        if self._telemetry is None:
            from app.adapters.telemetry import create_telemetry

            self._telemetry = create_telemetry(self.settings)
        return self._telemetry


@lru_cache(maxsize=1)
def get_container() -> Container:
    return Container()


def reset_container() -> None:
    get_container.cache_clear()
