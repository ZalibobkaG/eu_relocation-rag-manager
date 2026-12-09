from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    question: str


class FoundChunk(BaseModel):
    id: int
    source: str
    section: str
    content: str
    score: float  # итоговый балл RRF
    distance: float | None  # косинусное расстояние; None — чанк найден только полнотекстовым поиском
    vector_rank: int | None
    fulltext_rank: int | None


class RerankedChunks(BaseModel):
    """Ответ LLM-reranker: какие фрагменты помогают ответить на вопрос."""

    relevant_ids: list[int] = Field(
        description="id фрагментов, в которых есть информация для ответа, от самого полезного к менее полезному. Пустой список, если таких нет"
    )
