from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.ask import AskResponse
from app.services.knowledge import search
from app.services.llm import get_llm

# Правила тона, фактов и вызова менеджера — системный промпт ассистента
ASSISTANT_RULES = Path("data/assistant_rules.md").read_text(encoding="utf-8")

# Поиск ничего не нашёл: LLM не вызываем, вопрос сразу уходит менеджеру
NO_ANSWER = AskResponse(answer="Уточню этот вопрос у менеджера и вернусь с ответом.", source_ids=[], needs_manager=True)


async def ask(session: AsyncSession, question: str) -> AskResponse:
    found_chunks = await search(session, question)
    if not found_chunks:
        return NO_ANSWER

    fragments = "\n\n".join(f"[id {chunk.id}]\n{chunk.content}" for chunk in found_chunks)
    # strict: без него deepseek-flash в 1 случае из 3 отвечал текстом вместо вызова схемы и ответ был None
    return await get_llm().with_structured_output(AskResponse, strict=True).ainvoke([
        ("system", ASSISTANT_RULES),
        ("human", f"Фрагменты базы знаний:\n\n{fragments}\n\nВопрос клиента: {question}"),
    ])
