from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    postgres_user: str
    postgres_password: str
    postgres_host: str
    postgres_port: int
    postgres_db: str

    # Эмбеддинги: FRIDA (ai-forever), считается локально; размер вектора зависит от модели
    embedding_model: str = "ai-forever/FRIDA"
    embedding_dimensions: int = 1536

    # LLM для reranker и ответов: провайдер и модель для init_chat_model из LangChain
    ai_api_key: str
    llm_provider: str = "deepseek"
    llm_model: str = "deepseek-flash"
    # Модель-судья для автооценки (scripts/evaluate_assistant.py): другая и сильнее, чтобы не оценивать саму себя
    judge_model: str = "deepseek-v4-pro"

    # Telegram-бот (app/bot.py): токен от @BotFather; api не нужен, поэтому по умолчанию пустой.
    # Бот спрашивает агента через POST /ask сервиса api внутри Docker Compose
    telegram_bot_token: str = ""
    api_url: str = "http://api:8000"

    # Свой настоящий телефон для проверки платежей через кнопку «Поделиться контактом»:
    # scripts/load_business_data.py подставляет его первому выдуманному клиенту. В репозиторий не попадает
    demo_client_phone: str = ""

    # Поиск: сколько кандидатов берёт каждый из двух поисков и сколько из них после RRF уходит в reranker,
    # сколько чанков reranker оставляет и максимальное косинусное расстояние для векторного поиска.
    # 0.8 подобран на 20 тестовых вопросах: нерелевантные начинались с 0.833
    search_candidates: int = 20
    search_top_k: int = 5
    max_distance: float = 0.8

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def database_url(self) -> str:
        return f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def checkpointer_url(self) -> str:
        # Чекпоинтер LangGraph работает через psycopg, ему нужен адрес без драйвера SQLAlchemy
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"


settings = Settings()
