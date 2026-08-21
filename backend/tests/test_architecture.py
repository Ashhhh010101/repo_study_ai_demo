from pathlib import Path

import pytest
from pydantic import ValidationError

from app.adapters.rate_limit import MemoryRateLimiter
from app.adapters.retrieval import LexicalRetriever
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
