from sqlalchemy.orm import Session

from app.core.container import get_container
from app.core.ports import Retriever
from app.db import models


class RetrievalService:
    def __init__(self, retriever: Retriever | None = None) -> None:
        self.retriever = retriever or get_container().retriever()

    def retrieve_for_question(self, db: Session, project_id: int, question: str, limit: int = 6) -> list[dict]:
        matches = self.retriever.search(project_id, question, limit=limit, db=db)
        if matches:
            return matches

        chunks = (
            db.query(models.CodeChunk)
            .filter(models.CodeChunk.project_id == project_id)
            .limit(limit)
            .all()
        )
        return [
            {
                "chunk_id": chunk.id,
                "file_path": chunk.file.path if chunk.file else "",
                "content": chunk.content,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "summary": chunk.summary,
            }
            for chunk in chunks
        ]
