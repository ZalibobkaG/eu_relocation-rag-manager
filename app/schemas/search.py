from typing import Literal

from pydantic import BaseModel, Field

# Коды стран из поля country во frontmatter файлов data/knowledge/countries/*.md
Country = Literal["de", "pl", "lt", "nl", "fr", "gr", "gb"]


class SearchRequest(BaseModel):
    question: str
    country: Country | None = None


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


class KnowledgeSearchInput(BaseModel):
    """Аргументы инструмента search_knowledge_base, которые заполняет агент."""

    query: str = Field(description="Полный самостоятельный поисковый запрос: услуга и страна подставлены из истории диалога")
    country: Country | None = Field(
        description="Страна, о которой спрашивает клиент, с учётом истории диалога: de — Германия, pl — Польша, lt — Литва, "
        "nl — Нидерланды, fr — Франция, gr — Греция, gb — Великобритания. null, если страна не названа"
    )
