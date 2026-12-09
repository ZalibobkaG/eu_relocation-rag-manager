from pydantic import BaseModel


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
