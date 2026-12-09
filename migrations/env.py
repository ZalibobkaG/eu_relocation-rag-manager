import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from app.core.db import Base, engine
from app.models.chunk import Chunk  # noqa: F401  — чтобы таблица попала в Base.metadata для autogenerate
from app.models.telegram_user import TelegramUser  # noqa: F401
from app.models.vacancy import Vacancy  # noqa: F401
from app.models.client import Client, Payment  # noqa: F401

fileConfig(context.config.config_file_name)


def include_name(name, type_, parent_names):
    # Таблицы checkpoint* создаёт и мигрирует сам LangGraph (память диалогов).
    # Без фильтра autogenerate видит их в БД, но не в моделях, и пишет миграцию на удаление
    return not (type_ == "table" and name.startswith("checkpoint"))


def run_sync_migrations(connection: Connection):
    context.configure(connection=connection, target_metadata=Base.metadata, include_name=include_name)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    async with engine.connect() as connection:
        await connection.run_sync(run_sync_migrations)
    await engine.dispose()


asyncio.run(run_async_migrations())
