from __future__ import annotations

from hashlib import sha256
import math
import re
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings

_TOKENS = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,}")


class FeatureHashEmbedder:
    """Deterministic local embeddings; replaceable without changing retrieval logic."""

    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in _TOKENS.findall(text.lower()):
            digest = sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            vector[index] += -1.0 if digest[4] & 1 else 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class VectorRetriever:
    def __init__(self, settings: Settings, embedder: FeatureHashEmbedder | None = None) -> None:
        if not settings.database_url.startswith(("postgresql://", "postgresql+")):
            raise RuntimeError("Vector retrieval requires PostgreSQL with pgvector")
        try:
            from app.db.vector_models import RetrievalVector
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("Install requirements-production.txt for vector retrieval") from exc
        self.settings = settings
        self.model = RetrievalVector
        self.embedder = embedder or FeatureHashEmbedder(settings.vector_dimensions)

    def index(self, project_id: int, chunks: list[dict[str, Any]]) -> None:
        from app.db.session import SessionLocal

        with SessionLocal.begin() as db:
            db.execute(delete(self.model).where(self.model.project_id == project_id))
            db.add_all(
                self.model(
                    chunk_id=item["chunk_id"],
                    project_id=project_id,
                    payload=item,
                    embedding=self.embedder.embed(item["content"]),
                )
                for item in chunks
            )

    def search(
        self, project_id: int, query: str, limit: int = 6, db: Session | None = None
    ) -> list[dict[str, Any]]:
        from app.db.session import SessionLocal

        owns_session = db is None
        session = db or SessionLocal()
        try:
            distance = self.model.embedding.cosine_distance(self.embedder.embed(query))
            rows = session.execute(
                select(self.model.payload, distance.label("distance"))
                .where(self.model.project_id == project_id)
                .order_by(distance)
                .limit(limit)
            ).all()
            return [{**payload, "vector_score": 1.0 - float(value)} for payload, value in rows]
        finally:
            if owns_session:
                session.close()

    def readiness(self) -> tuple[bool, str]:
        from app.db.session import engine

        try:
            with engine.connect() as connection:
                connection.execute(select(1))
            return True, "pgvector"
        except Exception as exc:  # pragma: no cover
            return False, type(exc).__name__


class HybridRetriever:
    def __init__(self, lexical, vector, lexical_weight: float = 0.45) -> None:
        self.lexical = lexical
        self.vector = vector
        self.lexical_weight = lexical_weight

    def index(self, project_id: int, chunks: list[dict[str, Any]]) -> None:
        self.lexical.index(project_id, chunks)
        self.vector.index(project_id, chunks)

    def search(
        self, project_id: int, query: str, limit: int = 6, db: Session | None = None
    ) -> list[dict[str, Any]]:
        lexical = self.lexical.search(project_id, query, limit * 2, db)
        vector = self.vector.search(project_id, query, limit * 2, db)
        scores: dict[int, float] = {}
        payloads: dict[int, dict[str, Any]] = {}
        for rank, item in enumerate(lexical):
            key = int(item["chunk_id"])
            payloads[key] = item
            scores[key] = scores.get(key, 0.0) + self.lexical_weight / (rank + 1)
        for rank, item in enumerate(vector):
            key = int(item["chunk_id"])
            payloads[key] = item
            scores[key] = scores.get(key, 0.0) + (1 - self.lexical_weight) / (rank + 1)
        ranked = sorted(scores, key=scores.get, reverse=True)[:limit]
        return [{**payloads[key], "hybrid_score": scores[key]} for key in ranked]

    def readiness(self) -> tuple[bool, str]:
        lexical_ok, _ = self.lexical.readiness()
        vector_ok, detail = self.vector.readiness()
        return lexical_ok and vector_ok, f"hybrid:{detail}"
