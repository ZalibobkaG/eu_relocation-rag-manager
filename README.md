# RAG Relocation EU

RAG-ассистент для EU Relocation: отвечает на вопросы о переезде в Европу по базе знаний компании.

## Структура

```
rag-relocation-eu/
├── app/
│   ├── api/            # роуты FastAPI: /health, /search, /ask
│   ├── core/           # настройки из .env (config.py), async-сессия SQLAlchemy (db.py)
│   ├── models/         # таблицы БД (chunks)
│   ├── repositories/   # SQL-запросы: векторный и полнотекстовый поиск
│   ├── schemas/        # Pydantic-схемы запросов и ответов
│   ├── services/       # эмбеддинги FRIDA, гибридный поиск с RRF и LLM-reranker, агент ассистента (create_agent, поиск по базе — инструмент агента)
│   └── main.py
├── scripts/
│   └── index_knowledge.py  # индексация базы знаний
├── migrations/         # Alembic (async), применяются при старте контейнера
├── data/
│   ├── knowledge/      # база знаний в Markdown (сейчас примеры)
│   └── assistant_rules.md  # правила ответов для системного промпта
├── docker-compose.yml  # postgres (pgvector) + api
└── .env.example
```

## Запуск

```bash
cp .env.example .env
docker compose up -d --build
```

| Что | Адрес |
|---|---|
| Swagger | http://localhost:8010/docs |
| Проверка API и БД | http://localhost:8010/health |
| Postgres с хоста | localhost:55433 |

Остановить: `docker compose down`. `docker compose down -v` удаляет и данные БД.

## Вопрос ассистенту

`POST /ask` с `{"thread_id": "...", "question": "..."}`. История диалога хранится в Postgres по `thread_id` (таблицы `checkpoint*` создаёт LangGraph при старте API, Alembic их не трогает).

```bash
curl -X POST localhost:8010/ask -H 'Content-Type: application/json' -d '{"thread_id": "test-1", "question": "Сколько стоит ВНЖ?"}'
```

## Трейсы в Langfuse

Каждый `/ask` пишется в Langfuse Cloud: вызовы модели, поиск по базе, токены, время. Трейсы одного диалога объединены в сессию с id = `thread_id`. Ключи проекта — `LANGFUSE_*` в `.env` (см. `.env.example`).

## Индексация базы знаний

Полная переиндексация `data/knowledge/**/*.md` в таблицу `chunks` (старые чанки удаляются). Запускать после каждой правки базы:

```bash
docker compose run --rm api python -m scripts.index_knowledge
```

## Миграции

Новая миграция после изменения моделей (нужен запущенный `postgres`):

```bash
docker compose run --rm --no-deps -v "$PWD/migrations/versions:/srv/migrations/versions" api alembic revision --autogenerate -m "описание"
```
