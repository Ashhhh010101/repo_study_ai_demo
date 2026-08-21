from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.storage.vector_store import LocalVectorStore


class LexicalRetriever:
    """The original zero-infrastructure token-frequency retriever."""

    def __init__(self, store: LocalVectorStore | None = None) -> None:
        self.store = store or LocalVectorStore()

    def index(self, project_id: int, chunks: list[dict[str, Any]]) -> None:
        self.store.upsert_chunks(project_id, chunks)

    def search(
        self,
        project_id: int,
        query: str,
        limit: int = 6,
        db: Session | None = None,
    ) -> list[dict[str, Any]]:
        return self.store.search(project_id, query, limit)

    def readiness(self) -> tuple[bool, str]:
        try:
            self.store.settings.vector_store_dir.mkdir(parents=True, exist_ok=True)
            return True, "lexical"
        except OSError as exc:
            return False, type(exc).__name__


def create_retriever(settings: Settings):
    if settings.retrieval_backend == "lexical":
        return LexicalRetriever()
    from app.adapters.vector_retrieval import HybridRetriever, VectorRetriever

    vector = VectorRetriever(settings)
    return vector if settings.retrieval_backend == "vector" else HybridRetriever(
        LexicalRetriever(), vector
    )
