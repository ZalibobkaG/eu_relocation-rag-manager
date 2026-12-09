"""Полная переиндексация базы знаний: data/knowledge/**/*.md → таблица chunks.

Запуск: docker compose run --rm api python -m scripts.index_knowledge
"""
import asyncio
from pathlib import Path

import yaml
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from transformers import AutoTokenizer

from app.core.config import settings
from app.core.db import session_factory
from app.models.chunk import Chunk
from app.repositories.chunks import replace_chunks
from app.services.embeddings import get_embeddings

KNOWLEDGE_DIR = Path("data/knowledge")
HEADER_LEVELS = [("#", "h1"), ("##", "h2"), ("###", "h3")]
# Длина в токенах FRIDA: лимит модели 512, берём с запасом
CHUNK_SIZE = 400
CHUNK_OVERLAP = 60


async def main():
    header_splitter = MarkdownHeaderTextSplitter(HEADER_LEVELS)
    tokenizer = AutoTokenizer.from_pretrained(settings.embedding_model)
    size_splitter = RecursiveCharacterTextSplitter.from_huggingface_tokenizer(tokenizer, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

    # README.md описывает формат базы и сам в базу не входит
    paths = sorted(path for path in KNOWLEDGE_DIR.rglob("*.md") if path.name != "README.md")
    chunks = []
    for path in paths:
        _, front_matter, body = path.read_text(encoding="utf-8").split("---", 2)
        meta = yaml.safe_load(front_matter)
        for section in header_splitter.split_text(body):
            section_title = " > ".join(section.metadata[key] for _, key in HEADER_LEVELS if key in section.metadata)
            for piece in size_splitter.split_text(section.page_content):
                chunks.append(Chunk(
                    source=str(path.relative_to(KNOWLEDGE_DIR)),
                    section=section_title,
                    topic=meta["topic"],
                    country=meta.get("country"),
                    # Заголовки в тексте чанка дают контекст и эмбеддингу, и LLM
                    content=f"{section_title}\n\n{piece}",
                ))

    vectors = get_embeddings().embed_documents([chunk.content for chunk in chunks])
    for chunk, vector in zip(chunks, vectors):
        chunk.embedding = vector

    async with session_factory() as session:
        await replace_chunks(session, chunks)
        await session.commit()

    print(f"Файлов: {len(paths)}, чанков: {len(chunks)}")


if __name__ == "__main__":
    asyncio.run(main())
