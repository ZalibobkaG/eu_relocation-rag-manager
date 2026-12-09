import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.repositories.chunks import fulltext_search_chunks, vector_search_chunks
from app.schemas.search import FoundChunk
from app.services.embeddings import get_embeddings

# Константа Reciprocal Rank Fusion: сглаживает разницу между первыми местами списков
RRF_K = 60


async def search(session: AsyncSession, question: str) -> list[FoundChunk]:
    # FRIDA считает на CPU синхронно: в отдельном потоке, чтобы не блокировать event loop
    vector = await asyncio.to_thread(get_embeddings().embed_query, question)
    vector_rows = await vector_search_chunks(session, vector, settings.search_candidates, settings.max_distance)
    fulltext_rows = await fulltext_search_chunks(session, question, settings.search_candidates)

    # RRF: балл чанка — сумма 1 / (RRF_K + место) по каждому списку, где он нашёлся
    found_chunks: dict[int, FoundChunk] = {}
    for rank, row in enumerate(vector_rows, start=1):
        found_chunks[row.id] = FoundChunk(
            id=row.id, source=row.source, section=row.section, content=row.content,
            score=1 / (RRF_K + rank), distance=row.distance, vector_rank=rank, fulltext_rank=None,
        )
    for rank, row in enumerate(fulltext_rows, start=1):
        if row.id not in found_chunks:
            found_chunks[row.id] = FoundChunk(
                id=row.id, source=row.source, section=row.section, content=row.content,
                score=0, distance=None, vector_rank=None, fulltext_rank=None,
            )
        found_chunks[row.id].score += 1 / (RRF_K + rank)
        found_chunks[row.id].fulltext_rank = rank

    return sorted(found_chunks.values(), key=lambda chunk: chunk.score, reverse=True)[:settings.search_top_k]
