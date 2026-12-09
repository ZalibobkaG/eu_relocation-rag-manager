from sqlalchemy import Text, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk


async def replace_chunks(session: AsyncSession, chunks: list[Chunk]):
    # Удаляем все старые чанки и добавляем новые. Вызывается в скрипте индексации
    await session.execute(delete(Chunk))
    session.add_all(chunks)


async def vector_search_chunks(session: AsyncSession, vector: list[float], limit: int, max_distance: float):
    distance = Chunk.embedding.cosine_distance(vector)
    stmt = (
        select(Chunk.id, Chunk.source, Chunk.section, Chunk.content, distance.label("distance"))
        .where(distance <= max_distance)
        .order_by(distance)
        .limit(limit)
    )
    return (await session.execute(stmt)).all()


async def fulltext_search_chunks(session: AsyncSession, question: str, limit: int):
    # plainto_tsquery соединяет слова через И: в вопросе клиента почти всегда есть слова, которых нет в чанке.
    # Меняем на ИЛИ, а ts_rank_cd поднимает чанки, где совпало больше слов
    query = func.to_tsquery("russian", func.replace(func.plainto_tsquery("russian", question).cast(Text), "&", "|"))
    text_rank = func.ts_rank_cd(Chunk.content_tsv, query)
    stmt = (
        select(Chunk.id, Chunk.source, Chunk.section, Chunk.content)
        .where(Chunk.content_tsv.op("@@")(query))
        .order_by(text_rank.desc())
        .limit(limit)
    )
    return (await session.execute(stmt)).all()
