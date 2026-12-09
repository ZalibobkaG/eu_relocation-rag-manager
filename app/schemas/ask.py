from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    thread_id: str = Field(description="id диалога: по нему хранится история. В Telegram — id чата клиента")
    question: str
    telegram_user_id: int | None = Field(None, description="id клиента в Telegram: по нему инструменты находят его платежи. null — личные данные недоступны")


class AskResponse(BaseModel):
    """Ответ ассистента клиенту. Эта же схема — structured output для LLM."""

    answer: str = Field(description="Ответ клиенту по правилам и только по фрагментам базы знаний")
    source_ids: list[int] = Field(description="id фрагментов, из которых взяты факты ответа")
    needs_manager: bool = Field(description="true, если по правилам нужен менеджер или в фрагментах нет ответа")
