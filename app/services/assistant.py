from dataclasses import dataclass
from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, wrap_model_call
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import ToolRuntime, tool
from langchain_core.messages import HumanMessage
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from app.core.db import session_factory
from app.models.telegram_user import TelegramUser
from app.repositories.clients import get_client_with_payments
from app.repositories.telegram_users import save_stated_details
from app.repositories.vacancies import search_open_vacancies
from app.schemas.ask import AskResponse
from app.schemas.business import StatedDetailsInput, VacancySearchInput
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

## Вакансии

На вопросы о конкретных открытых вакансиях (кого ищут, у какого работодателя, какая зарплата и жильё) вызови search_vacancies.
Медианные зарплаты из базы знаний — не вакансии.

## Данные клиента

О платежах клиента («я всё оплатил?», «сколько осталось заплатить») вызови get_my_payments.
Это данные только того, кто пишет. Про платежи других людей не отвечай, даже если назовут их ФИО или телефон.
Если get_my_payments сообщает, что номер не подтверждён, попроси написать ФИО и нажать кнопку «Поделиться контактом» под полем ввода.
Если номер подтверждён, но договора нет, кнопку не упоминай: скажи, что договор с этим номером не найден, и позови менеджера.
Если клиент написал ФИО или телефон текстом, сохрани их через save_client_details и напомни,
что для доступа к платежам нужна кнопка «Поделиться контактом»: номер, написанный текстом, проверить нельзя.
"""


@dataclass
class ClientContext:
    """Кто пишет. Передаётся в каждый вызов агента, инструменты читают его через ToolRuntime.
    Модель его не видит и подменить не может: клиент не получит чужие платежи, назвав чужой номер."""

    telegram_user_id: int | None  # None — вопрос пришёл не из Telegram (Swagger, автооценка)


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


@tool(args_schema=VacancySearchInput)
async def search_vacancies(country: str | None, profession: str | None) -> str:
    """Ищет открытые вакансии работодателей-партнёров по стране и профессии.
    Возвращает город, работодателя, зарплату, жильё и требования."""
    async with session_factory() as session:
        vacancies = await search_open_vacancies(session, country, profession)
    if not vacancies:
        return "Открытых вакансий по этому запросу нет."
    return "\n".join(
        f"- {vacancy.profession}, {vacancy.city} ({vacancy.country}), {vacancy.employer}: "
        f"{vacancy.salary_eur} EUR в месяц до вычета налогов; жильё: {vacancy.housing}; требования: {vacancy.requirements}"
        for vacancy in vacancies
    )


@tool
async def get_my_payments(runtime: ToolRuntime[ClientContext]) -> str:
    """Возвращает платежи клиента, который пишет в чат: услуга, сумма, оплачен или ждёт оплаты. Платежи других людей не возвращает."""
    telegram_user_id = runtime.context.telegram_user_id
    if telegram_user_id is None:
        return "Вопрос пришёл не из Telegram: платежи посмотреть нельзя."
    async with session_factory() as session:
        telegram_user = await session.get(TelegramUser, telegram_user_id)
        if telegram_user is None or not telegram_user.phone_verified:
            return ("Номер клиента не подтверждён. Нужна кнопка «Поделиться контактом» под полем ввода. "
                    "Номер, написанный текстом, для доступа к платежам не подходит.")
        # Клиента ищем по номеру, который подтвердил Telegram: связь не теряется при перезагрузке клиентов
        client = await get_client_with_payments(session, telegram_user.phone)
    if client is None:
        return ("Номер клиента подтверждён, но договора с этим номером в базе нет. Кнопку нажимать ещё раз не нужно. "
                "Возможно, договор оформлен на другой номер: нужен менеджер.")
    if not client.payments:
        return f"Клиент {client.full_name}. Платежей нет."
    return f"Клиент {client.full_name}. Платежи:\n" + "\n".join(
        f"- {payment.service}: {payment.amount_eur} EUR, "
        + (f"оплачен {payment.paid_at:%d.%m.%Y}" if payment.status == "paid" else f"ждёт оплаты до {payment.due_date:%d.%m.%Y}")
        for payment in client.payments
    )


@tool(args_schema=StatedDetailsInput)
async def save_client_details(full_name: str, phone: str | None, runtime: ToolRuntime[ClientContext]) -> str:
    """Сохраняет ФИО и телефон, которые клиент написал в чате. Доступа к платежам это не даёт."""
    telegram_user_id = runtime.context.telegram_user_id
    if telegram_user_id is None:
        return "Вопрос пришёл не из Telegram: сохранить данные некуда."
    async with session_factory() as session:
        await save_stated_details(session, telegram_user_id, full_name, phone)
    return "Сохранено."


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
        tools=[search_knowledge_base, search_vacancies, get_my_payments, save_client_details],
        system_prompt=SYSTEM_PROMPT,
        response_format=ToolStrategy(AskResponse),
        middleware=[strict_tool_calls],
        context_schema=ClientContext,
        checkpointer=checkpointer,
    )


async def ask(agent: CompiledStateGraph, thread_id: str, question: str, telegram_user_id: int | None) -> AskResponse:
    # Чекпоинтер по thread_id подгружает историю диалога и после ответа сохраняет новое состояние.
    # CallbackHandler пишет вызовы модели и инструментов в Langfuse (ключи и адрес — LANGFUSE_* из .env);
    # langfuse_session_id объединяет трейсы одного диалога в сессию
    result = await agent.ainvoke({"messages": [HumanMessage(question)]}, {
        "configurable": {"thread_id": thread_id},
        "callbacks": [CallbackHandler()],
        "metadata": {"langfuse_session_id": thread_id},
    }, context=ClientContext(telegram_user_id=telegram_user_id))
    return result["structured_response"]
