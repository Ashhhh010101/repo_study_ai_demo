from __future__ import annotations

from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import tarfile
from threading import Lock

from app.core.config import Settings


class S3RepositoryStorage:
    """S3-backed repository snapshots with a bounded local working cache."""

    _locks: dict[str, Lock] = {}

    def __init__(self, settings: Settings) -> None:
        try:
            import boto3
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("Install requirements-production.txt for S3 support") from exc
        self.settings = settings
        credentials: dict[str, str] = {}
        if settings.s3_access_key_id:
            credentials["aws_access_key_id"] = settings.s3_access_key_id.get_secret_value()
        if settings.s3_secret_access_key:
            credentials["aws_secret_access_key"] = settings.s3_secret_access_key.get_secret_value()
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            **credentials,
        )
        self.bucket = settings.s3_bucket or ""

    def get_repo_key(self, repo_url: str, branch: str | None, commit: str | None) -> str:
        source = f"{repo_url.lower().rstrip('/')}|{branch or ''}|{commit or ''}"
        return hashlib.sha256(source.encode()).hexdigest()[:32]

    def get_repo_path(self, repo_url: str, branch: str | None, commit: str | None) -> Path:
        key = self.get_repo_key(repo_url, branch, commit)
        return self.settings.repos_dir / key

    @classmethod
    def lock_for(cls, key: str) -> Lock:
        cls._locks.setdefault(key, Lock())
        return cls._locks[key]

    @staticmethod
    def write_metadata(path: Path, repo_url: str, branch: str | None, commit: str | None) -> None:
        (path / ".repo-study-meta.json").write_text(
            json.dumps({"repo_url": repo_url, "branch": branch, "commit": commit}),
            encoding="utf-8",
        )

    def persist(self, key: str, path: Path) -> None:
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as bundle:
            bundle.add(path, arcname="repository", recursive=True)
        archive.seek(0)
        self.client.upload_fileobj(
            archive,
            self.bucket,
            f"repositories/{key}.tar.gz",
            ExtraArgs={"ServerSideEncryption": "AES256"},
        )

    def readiness(self) -> tuple[bool, str]:
        try:
            self.client.head_bucket(Bucket=self.bucket)
            return True, "s3"
        except Exception as exc:  # pragma: no cover - integration boundary
            return False, type(exc).__name__
