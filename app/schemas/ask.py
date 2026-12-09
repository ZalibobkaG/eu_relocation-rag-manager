from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    """Ответ ассистента клиенту. Эта же схема — structured output для LLM."""

    answer: str = Field(description="Ответ клиенту по правилам и только по фрагментам базы знаний")
    source_ids: list[int] = Field(description="id фрагментов, из которых взяты факты ответа")
    needs_manager: bool = Field(description="true, если по правилам нужен менеджер или в фрагментах нет ответа")
