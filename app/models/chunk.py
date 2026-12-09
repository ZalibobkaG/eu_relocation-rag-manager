from pgvector.sqlalchemy import Vector
from sqlalchemy import Computed, Index, Text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.db import Base


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        # HNSW: приближённый поиск ближайших соседей по косинусному расстоянию без перебора всех строк
        Index("ix_chunks_embedding", "embedding", postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"}),
        # GIN: полнотекстовый поиск по точным словам и терминам
        Index("ix_chunks_content_tsv", "content_tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str]  # путь файла внутри data/knowledge
    section: Mapped[str]  # заголовки раздела: «Германия > Профессии и зарплаты»
    topic: Mapped[str]
    country: Mapped[str | None]
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(settings.embedding_dimensions))
    # Считается самим Postgres из content: русский стемминг, латиница — английским стеммером
    content_tsv: Mapped[str] = mapped_column(TSVECTOR, Computed("to_tsvector('russian', content)", persisted=True))
