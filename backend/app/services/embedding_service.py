from app.core.container import get_container
from app.core.ports import Retriever


class EmbeddingService:
    def __init__(self, retriever: Retriever | None = None) -> None:
        self.retriever = retriever or get_container().retriever()

    def index_project_chunks(self, project_id: int, chunks: list[dict]) -> None:
        self.retriever.index(project_id, chunks)
