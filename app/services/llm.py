from functools import cache

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.core.config import settings


@cache
def get_llm() -> BaseChatModel:
    # Провайдер и модель из настроек: смена LLM — правка .env, код не меняется
    return init_chat_model(settings.llm_model, model_provider=settings.llm_provider, api_key=settings.ai_api_key)
