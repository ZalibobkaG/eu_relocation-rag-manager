from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, wrap_model_call
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from langchain_core.messages import HumanMessage
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from app.core.db import session_factory
from app.schemas.ask import AskResponse
from app.schemas.search import KnowledgeSearchInput
from app.services.knowledge import search
from app.services.llm import get_llm

# Правила тона, фактов и вызова менеджера из assistant_rules.md плюс правило, когда искать по базе
SYSTEM_PROMPT = Path("data/assistant_rules.md").read_text(encoding="utf-8") + """
## Поиск по базе знаний

На любой вопрос о переезде, услугах, ценах, сроках, документах, странах и работе сначала вызови search_knowledge_base.
Запрос пиши полным и самостоятельным: подставь из истории диалога, о какой услуге и стране речь
(«а что в него входит?» после вопроса о ВНЖ → «что входит в услугу ВНЖ»).
На приветствие, благодарность и прощание отвечай без поиска.
"""


# args_schema: описания аргументов для модели — через Pydantic Field, как в документации LangChain (tools)
@tool(args_schema=KnowledgeSearchInput)
async def search_knowledge_base(query: str, country: str | None) -> str:
    """Ищет фрагменты базы знаний компании о переезде в Европу. Если указана страна, ищет только в её разделах и в общих.
    Возвращает фрагменты с id или сообщение, что ничего не найдено."""
    async with session_factory() as session:
        found_chunks = await search(session, query, country)
    if not found_chunks:
        return "В базе знаний ничего не найдено."
    # Метки [id N] нужны, чтобы модель указала в source_ids, откуда взяты факты
    return "\n\n".join(f"[id {chunk.id}]\n{chunk.content}" for chunk in found_chunks)


@wrap_model_call
async def strict_tool_calls(request: ModelRequest, handler):
    # strict: deepseek-flash без него в 2 случаях из 6 отвечал текстом, хотя вызов инструмента обязателен,
    # и structured_response оставался пустым. Со strict — 6 из 6 вызовов инструмента
    return await handler(request.override(model_settings={**request.model_settings, "strict": True}))


def build_agent(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    # create_agent собирает граф LangGraph: модель → инструмент → модель ... → ответ по схеме AskResponse.
    # ToolStrategy: ответ по схеме — тоже вызов инструмента, поэтому модель обязана вызвать
    # либо поиск, либо AskResponse и не может ответить свободным текстом
    return create_agent(
        get_llm(),
        tools=[search_knowledge_base],
        system_prompt=SYSTEM_PROMPT,
        response_format=ToolStrategy(AskResponse),
        middleware=[strict_tool_calls],
        checkpointer=checkpointer,
    )


async def ask(agent: CompiledStateGraph, thread_id: str, question: str) -> AskResponse:
    # Чекпоинтер по thread_id подгружает историю диалога и после ответа сохраняет новое состояние.
    # CallbackHandler пишет вызовы модели и инструментов в Langfuse (ключи и адрес — LANGFUSE_* из .env);
    # langfuse_session_id объединяет трейсы одного диалога в сессию
    result = await agent.ainvoke({"messages": [HumanMessage(question)]}, {
        "configurable": {"thread_id": thread_id},
        "callbacks": [CallbackHandler()],
        "metadata": {"langfuse_session_id": thread_id},
    })
    return result["structured_response"]
