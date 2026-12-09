import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from app.core.db import Base, engine
from app.models.chunk import Chunk  # noqa: F401  — чтобы таблица попала в Base.metadata для autogenerate

fileConfig(context.config.config_file_name)


def run_sync_migrations(connection: Connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    async with engine.connect() as connection:
        await connection.run_sync(run_sync_migrations)
    await engine.dispose()


asyncio.run(run_async_migrations())
