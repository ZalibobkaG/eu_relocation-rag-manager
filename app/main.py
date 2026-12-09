from contextlib import asynccontextmanager

from fastapi import FastAPI
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.api.ask import router as ask_router
from app.api.health import router as health_router
from app.api.search import router as search_router
from app.core.config import settings
from app.services.assistant import build_agent


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Память диалогов: чекпоинтер LangGraph хранит состояние агента в Postgres через свой пул psycopg.
    # Параметры подключения — те, что требует AsyncPostgresSaver
    async with AsyncConnectionPool(
        settings.checkpointer_url,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=False,
    ) as pool:
        # Ответ агента (AskResponse) хранится в состоянии; LangGraph восстанавливает из БД
        # только разрешённые классы, поэтому схему регистрируем явно
        checkpointer = AsyncPostgresSaver(
            pool, serde=JsonPlusSerializer(allowed_msgpack_modules=[("app.schemas.ask", "AskResponse")])
        )
        # Создаёт таблицы checkpoint* при первом запуске; ими управляет LangGraph
        await checkpointer.setup()
        app.state.assistant_agent = build_agent(checkpointer)
        yield


app = FastAPI(title="rag-relocation-eu", lifespan=lifespan)
app.include_router(health_router)
app.include_router(search_router)
app.include_router(ask_router)
