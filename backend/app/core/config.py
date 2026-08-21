from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Repo Study AI"
    app_mode: Literal["local", "production"] = "local"
    database_url: str = "sqlite:///./repo_study_ai.db"
    redis_url: str | None = None
    storage_backend: Literal["local", "s3"] = "local"
    retrieval_backend: Literal["lexical", "vector", "hybrid"] = "lexical"
    job_backend: Literal["inline", "worker"] = "inline"
    cache_backend: Literal["memory", "redis"] = "memory"
    rate_limiter_backend: Literal["memory", "redis"] = "memory"
    auth_backend: Literal["project_token", "trusted_header"] = "project_token"
    otel_enabled: bool = False
    otel_service_name: str = "repo-study-ai"
    otel_exporter_otlp_endpoint: str | None = None
    data_dir: Path = Field(default=Path("./data"))
    repos_dir: Path = Field(default=Path("./data/repos"))
    vector_store_dir: Path = Field(default=Path("./data/vector_store"))
    max_file_size_bytes: int = Field(default=512_000, ge=1_024, le=5_000_000)
    max_scanned_files: int = Field(default=5_000, ge=1, le=50_000)
    max_total_scan_bytes: int = Field(
        default=50_000_000,
        ge=10_000,
        le=500_000_000,
    )
    max_chunk_chars: int = Field(default=4_000, ge=500, le=20_000)
    analysis_max_workers: int = Field(default=4, ge=1, le=16)
    request_timeout_seconds: int = Field(default=90, ge=5, le=600)
    provider_max_retries: int = Field(default=2, ge=0, le=6)
    clone_timeout_seconds: int = Field(default=180, ge=10, le=1_800)
    max_repo_clone_bytes: int = Field(default=200_000_000, ge=1_000_000, le=2_000_000_000)
    rate_limit_window_seconds: int = Field(default=60, ge=10, le=3_600)
    analyze_rate_limit: int = Field(default=3, ge=1, le=100)
    chat_rate_limit: int = Field(default=20, ge=1, le=200)
    visit_rate_limit: int = Field(default=10, ge=1, le=100)
    rate_limit_max_clients: int = Field(default=10_000, ge=100, le=100_000)
    gemini_model: str = "gemini-3.5-flash"
    supported_gemini_models: list[str] = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-pro", "gemini-2.5-flash"]
    gemini_max_output_tokens: int = Field(default=8_192, ge=256, le=65_536)
    llm_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    summary_cache_entries: int = Field(default=512, ge=0, le=10_000)
    cors_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    allowed_hosts: list[str] = ["127.0.0.1", "localhost", "testserver"]
    database_pool_size: int = Field(default=10, ge=1, le=100)
    database_max_overflow: int = Field(default=20, ge=0, le=200)
    database_pool_recycle_seconds: int = Field(default=1_800, ge=30, le=86_400)
    redis_socket_timeout_seconds: float = Field(default=2.0, ge=0.1, le=30.0)
    job_timeout_seconds: int = Field(default=900, ge=30, le=7_200)
    job_max_retries: int = Field(default=3, ge=0, le=10)
    cleanup_project_ttl_hours: int = Field(default=168, ge=1, le=8_760)
    cleanup_failed_job_ttl_hours: int = Field(default=24, ge=1, le=720)
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str = "us-east-1"
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    vector_dimensions: int = Field(default=384, ge=8, le=8_192)

    @model_validator(mode="after")
    def validate_enabled_infrastructure(self) -> "Settings":
        uses_redis = (
            self.cache_backend == "redis"
            or self.rate_limiter_backend == "redis"
            or self.job_backend == "worker"
        )
        if uses_redis and not self.redis_url:
            raise ValueError("REDIS_URL is required when a Redis-backed component is enabled")
        if self.storage_backend == "s3" and not self.s3_bucket:
            raise ValueError("S3_BUCKET is required when STORAGE_BACKEND=s3")
        if self.app_mode == "production" and not self.database_url.startswith(
            ("postgresql://", "postgresql+")
        ):
            raise ValueError("Production mode requires a PostgreSQL DATABASE_URL")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.repos_dir.mkdir(parents=True, exist_ok=True)
    settings.vector_store_dir.mkdir(parents=True, exist_ok=True)
    return settings


def reset_settings_cache() -> None:
    """Test/deployment hook for reloading configuration after environment changes."""
    get_settings.cache_clear()
