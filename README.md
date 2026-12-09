# RAG Relocation EU

- RAG-ассистент для бизнеса: он отвечает клиентам в Telegram на русском языке, опираясь на базу знаний и базу данных компании.
- Поиск гибридный: векторный (эмбеддинги FRIDA, pgvector, индекс HNSW) и полнотекстовый Postgres объединяются через Reciprocal Rank Fusion, затем результаты отбирает LLM-reranker.
- Агент на LangChain (LangGraph) хранит историю диалогов в Postgres и сам выбирает инструменты; Telegram id для платежей передаётся через ToolRuntime, поэтому модель не может его подменить и показать чужие данные.
- Стек: Python, FastAPI (async), SQLAlchemy 2 + asyncpg, Alembic, PostgreSQL, aiogram, DeepSeek (интегрировать другую - поменять две строчки), Docker Compose; трейсы и автооценка ответов на эталонном наборе вопросов (LLM-as-a-judge) — в Langfuse.

## Структура

```
rag-relocation-eu/
├── app/
│   ├── api/            # роуты FastAPI: /health, /search, /ask
│   ├── core/           # настройки из .env (config.py), async-сессия SQLAlchemy (db.py)
│   ├── models/         # таблицы БД (chunks, telegram_users, vacancies, clients, payments)
│   ├── repositories/   # SQL-запросы: векторный и полнотекстовый поиск, вакансии, клиенты и платежи, клиенты Telegram
│   ├── schemas/        # Pydantic-схемы запросов и ответов
│   ├── services/       # эмбеддинги FRIDA, гибридный поиск с RRF и LLM-reranker, агент ассистента (create_agent) и его инструменты: база знаний, вакансии, платежи, ФИО и телефон клиента
│   ├── bot.py          # Telegram-бот: личка → POST /ask
│   └── main.py
├── scripts/
│   ├── index_knowledge.py     # индексация базы знаний
│   ├── evaluate_assistant.py  # автооценка ассистента в Langfuse
│   └── load_business_data.py  # выдуманные вакансии, клиенты и платежи из data/business
├── migrations/         # Alembic (async), применяются при старте контейнера
├── data/
│   ├── knowledge/      # база знаний в Markdown (сейчас примеры)
│   ├── business/       # выдуманные вакансии, клиенты и платежи (YAML)
│   └── assistant_rules.md  # правила ответов для системного промпта
├── docker-compose.yml  # postgres (pgvector) + api + bot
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

`POST /ask` с `{"thread_id": "...", "question": "..."}`. Необязательное `telegram_user_id` — для личных данных (платежи). История диалога хранится в Postgres по `thread_id` (таблицы `checkpoint*` создаёт LangGraph при старте API, Alembic их не трогает).

```bash
curl -X POST localhost:8010/ask -H 'Content-Type: application/json' -d '{"thread_id": "test-1", "question": "Сколько стоит ВНЖ?"}'
```

## Трейсы в Langfuse

Каждый `/ask` пишется в Langfuse Cloud: вызовы модели, поиск по базе, токены, время. Трейсы одного диалога объединены в сессию с id = `thread_id`. Ключи проекта — `LANGFUSE_*` в `.env` (см. `.env.example`).

## Telegram-бот

Клиент пишет боту в личку, бот отвечает через `POST /ask` сервиса `api`. История диалога — по `thread_id` = `tg-<id чата>`.
Каждый клиент сохраняется в таблицу `telegram_users`: id Telegram (постоянный), username, имя, язык, Premium, время первого и последнего сообщения. Username и имя обновляются при каждом сообщении.

1. Создать бота у @BotFather (`/newbot`), токен вписать в `.env`: `TELEGRAM_BOT_TOKEN=...`.
2. `docker compose up -d --build bot`

Логи: `docker compose logs -f bot`.

## Вакансии, клиенты и платежи

Данные «действующего бизнеса» — таблицы `vacancies`, `clients`, `payments` в том же Postgres. Тестовые данные выдуманы и лежат в `data/business/`; загрузка (старые записи этих таблиц удаляются):

```bash
docker compose run --rm api python -m scripts.load_business_data
```

Инструменты агента:

| Инструмент | Что делает |
|---|---|
| `search_vacancies` | открытые вакансии по стране и профессии, обычный SQL-запрос |
| `get_my_payments` | платежи того, кто пишет. Telegram id берётся из `ToolRuntime` (`context_schema=ClientContext`), а не у модели: назвав чужой номер, чужие платежи не получить |
| `save_client_details` | сохраняет ФИО и телефон, написанные текстом, в `telegram_users`. Доступа к платежам не даёт |

Клиента Telegram-пользователя находим только по номеру из кнопки «Поделиться контактом»: Telegram присылает номер самого пользователя, он хранится в `telegram_users` (`phone_verified = true`), `get_my_payments` каждый раз ищет клиента с этим номером. Чтобы проверить на себе, впишите свой телефон в `.env` (`DEMO_CLIENT_PHONE=+77001234567`) и перезагрузите данные: он достанется первому выдуманному клиенту. `run --rm` создаёт новый контейнер и читает свежий `.env`; `exec` в уже запущенном контейнере видит `.env` на момент его создания.

## Автооценка ассистента

Эталонные вопросы — `data/eval_questions.yaml`. Скрипт загружает их в Langfuse как Dataset `assistant-eval`, прогоняет агента и ставит оценки: `correctness` — модель-судья (`judge_model` в `app/core/config.py`) сравнивает ответ с эталоном, `needs_manager` — совпадение флага с ожидаемым. Результаты — в Langfuse, раздел Experiments.

```bash
docker compose run --rm api python -m scripts.evaluate_assistant
```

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
