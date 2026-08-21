from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

try:
    from pgvector.sqlalchemy import Vector
except ImportError as exc:  # pragma: no cover - production extra
    raise ImportError("pgvector is required for PostgreSQL vector retrieval") from exc

from app.core.config import get_settings
from app.db.session import Base


class RetrievalVector(Base):
    __tablename__ = "retrieval_vectors"

    chunk_id: Mapped[int] = mapped_column(
        ForeignKey("code_chunks.id", ondelete="CASCADE"), primary_key=True
    )
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(get_settings().vector_dimensions))
