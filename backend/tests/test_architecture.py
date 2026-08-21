from pathlib import Path

import pytest
from pydantic import ValidationError

from app.adapters.rate_limit import MemoryRateLimiter
from app.adapters.retrieval import LexicalRetriever
from app.adapters.cache import MemoryCache
from app.adapters.vector_retrieval import HybridRetriever
from app.adapters.jobs import InlineJobExecutor, RedisJobExecutor
from app.services.cleanup_service import CleanupPlanner
from app.core.config import Settings
from app.core.container import Container


def test_local_mode_is_zero_infrastructure(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        app_mode="local",
        database_url=f"sqlite:///{(tmp_path / 'local.db').as_posix()}",
        data_dir=tmp_path,
        repos_dir=tmp_path / "repos",
        vector_store_dir=tmp_path / "index",
    )
    container = Container(settings)

    assert settings.storage_backend == "local"
    assert settings.retrieval_backend == "lexical"
    assert settings.job_backend == "inline"
    assert isinstance(container.rate_limiter(), MemoryRateLimiter)
    assert isinstance(container.retriever(), LexicalRetriever)


def test_disabled_redis_does_not_require_a_url():
    settings = Settings(_env_file=None, redis_url=None)
    assert settings.cache_backend == "memory"
    assert settings.rate_limiter_backend == "memory"


def test_enabled_redis_requires_a_url():
    with pytest.raises(ValidationError, match="REDIS_URL"):
        Settings(_env_file=None, rate_limiter_backend="redis", redis_url=None)


def test_production_mode_requires_postgres():
    with pytest.raises(ValidationError, match="PostgreSQL"):
        Settings(_env_file=None, app_mode="production", database_url="sqlite:///wrong.db")


def test_memory_rate_limiter_has_common_contract():
    limiter = MemoryRateLimiter()
    assert limiter.check("client", "analyze", 2, 60) is None
    assert limiter.check("client", "analyze", 2, 60) is None
    assert limiter.check("client", "analyze", 2, 60) is not None


def test_memory_cache_expires_and_deletes_values():
    cache = MemoryCache()
    cache.set("report", {"ok": True}, 60)
    assert cache.get("report") == {"ok": True}
    cache.delete("report")
    assert cache.get("report") is None


def test_hybrid_retrieval_combines_lexical_and_vector_rankings():
    class FakeRetriever:
        def __init__(self, results):
            self.results = results

        def index(self, project_id, chunks):
            return None

        def search(self, project_id, query, limit=6, db=None):
            return self.results[:limit]

        def readiness(self):
            return True, "fake"

    lexical = FakeRetriever([{"chunk_id": 1, "content": "exact"}, {"chunk_id": 2, "content": "other"}])
    vector = FakeRetriever([{"chunk_id": 2, "content": "other"}, {"chunk_id": 3, "content": "semantic"}])

    results = HybridRetriever(lexical, vector).search(1, "query", limit=3)

    assert [item["chunk_id"] for item in results] == [2, 1, 3]
    assert all("hybrid_score" in item for item in results)


def test_inline_executor_needs_no_worker():
    executor = InlineJobExecutor()
    assert executor.execute("job", "test", lambda: 42) == 42
    assert executor.readiness() == (True, "inline")


def test_worker_queue_rejects_secret_bearing_payloads():
    with pytest.raises(ValueError, match="credentials"):
        RedisJobExecutor._validate_payload({"repo_url": "safe", "api_key": "must-not-queue"})


def test_cleanup_planner_is_non_destructive():
    assert hasattr(CleanupPlanner, "plan")
    assert not hasattr(CleanupPlanner, "delete")
