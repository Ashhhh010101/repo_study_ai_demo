from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, TypeVar

from pydantic import SecretStr
from sqlalchemy.orm import Session

T = TypeVar("T")


class RepositoryStorage(Protocol):
    def get_repo_key(self, repo_url: str, branch: str | None, commit: str | None) -> str: ...

    def get_repo_path(self, repo_url: str, branch: str | None, commit: str | None) -> Path: ...

    def lock_for(self, key: str): ...

    def write_metadata(
        self, path: Path, repo_url: str, branch: str | None, commit: str | None
    ) -> None: ...

    def persist(self, key: str, path: Path) -> None: ...

    def readiness(self) -> tuple[bool, str]: ...


class Retriever(Protocol):
    def index(self, project_id: int, chunks: list[dict[str, Any]]) -> None: ...

    def search(
        self,
        project_id: int,
        query: str,
        limit: int = 6,
        db: Session | None = None,
    ) -> list[dict[str, Any]]: ...

    def readiness(self) -> tuple[bool, str]: ...


class RateLimiter(Protocol):
    def check(self, client_id: str, bucket: str, limit: int, window_seconds: int) -> int | None:
        """Return retry-after seconds when rejected, otherwise None."""
        ...

    def readiness(self) -> tuple[bool, str]: ...


class Cache(Protocol):
    def get(self, key: str) -> Any | None: ...

    def set(self, key: str, value: Any, ttl_seconds: int) -> None: ...

    def delete(self, key: str) -> None: ...

    def readiness(self) -> tuple[bool, str]: ...


class JobExecutor(Protocol):
    def execute(self, job_id: str, operation: str, task: Callable[[], T]) -> T: ...

    def readiness(self) -> tuple[bool, str]: ...


class LLMProvider(Protocol):
    name: str

    def generate(
        self,
        prompt: str,
        api_key: SecretStr,
        model: str,
        response_mime_type: str,
    ) -> str: ...


class Telemetry(Protocol):
    def span(self, name: str, **attributes: object): ...

    def readiness(self) -> tuple[bool, str]: ...
