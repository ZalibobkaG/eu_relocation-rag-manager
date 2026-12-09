# RAG Relocation EU

RAG-ассистент для EU Relocation: отвечает на вопросы о переезде в Европу по базе знаний компании. План и решения — [PLAN.md](PLAN.md).

## Структура

```
rag-relocation-eu/
├── app/
│   ├── api/            # роуты FastAPI
│   ├── core/           # настройки из .env (config.py), async-сессия SQLAlchemy (db.py)
│   └── main.py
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
