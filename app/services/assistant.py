from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph

from app.core.db import session_factory
from app.schemas.ask import AskResponse, MessageType
from app.services.knowledge import search
from app.services.llm import get_llm

# Правила тона, фактов и вызова менеджера — системный промпт ассистента
ASSISTANT_RULES = Path("data/assistant_rules.md").read_text(encoding="utf-8")

CLASSIFY_PROMPT = """Определи тип последнего сообщения клиента компании, которая помогает переехать на работу в Европу.
- knowledge — вопрос о переезде, услугах, ценах, сроках, документах, странах, работе в Европе.
- small_talk — приветствие, благодарность, прощание, вежливая реплика без вопроса.
- manager — клиент просит связаться с человеком, жалуется, хочет оплатить или подписать договор, спрашивает о своей заявке, или сообщение не связано с переездом.
Учитывай историю диалога: короткое уточнение вроде «а сколько это стоит?» после вопроса о переезде — knowledge."""

SMALL_TALK_RULE = """
## Сейчас
Клиент поздоровался, поблагодарил или написал вежливую реплику без вопроса. Ответь коротко и предложи помочь с вопросами о переезде. Факты о ценах, сроках и странах не называй, source_ids — пустой список, needs_manager — false.
"""

# Поиск ничего не нашёл: LLM не вызываем, вопрос сразу уходит менеджеру
NO_ANSWER = AskResponse(answer="Уточню этот вопрос у менеджера и вернусь с ответом.", source_ids=[], needs_manager=True)
TO_MANAGER = AskResponse(answer="Передаю ваше сообщение менеджеру, он ответит в этом чате.", source_ids=[], needs_manager=True)


class AssistantState(TypedDict):
    # История диалога: add_messages дописывает новые сообщения к сохранённым, а не заменяет их
    messages: Annotated[list[AnyMessage], add_messages]
    message_type: str
    # Чанки и ответ хранятся словарями: чекпоинтер сериализует состояние, и простые типы не требуют настройки
    found_chunks: list[dict]
    response: dict


def reply(response: AskResponse) -> dict:
    return {"response": response.model_dump(), "messages": [AIMessage(response.answer)]}


async def classify_message(state: AssistantState) -> dict:
    # strict: без него deepseek-flash в 1 случае из 3 отвечал текстом вместо вызова схемы
    classified = await get_llm().with_structured_output(MessageType, strict=True).ainvoke([
        ("system", CLASSIFY_PROMPT), *state["messages"],
    ])
    return {"message_type": classified.message_type}


async def search_knowledge(state: AssistantState) -> dict:
    async with session_factory() as session:
        found_chunks = await search(session, state["messages"][-1].content)
    return {"found_chunks": [chunk.model_dump() for chunk in found_chunks]}


async def answer_question(state: AssistantState) -> dict:
    if not state["found_chunks"]:
        return reply(NO_ANSWER)

    fragments = "\n\n".join(f"[id {chunk['id']}]\n{chunk['content']}" for chunk in state["found_chunks"])
    question = state["messages"][-1].content
    # Предыдущие сообщения идут как история диалога, последнее заменяется вопросом с фрагментами
    response = await get_llm().with_structured_output(AskResponse, strict=True).ainvoke([
        ("system", ASSISTANT_RULES),
        *state["messages"][:-1],
        ("human", f"Фрагменты базы знаний:\n\n{fragments}\n\nВопрос клиента: {question}"),
    ])
    return reply(response)


async def answer_small_talk(state: AssistantState) -> dict:
    response = await get_llm().with_structured_output(AskResponse, strict=True).ainvoke([
        ("system", ASSISTANT_RULES + SMALL_TALK_RULE), *state["messages"],
    ])
    return reply(response)


async def hand_over_to_manager(state: AssistantState) -> dict:
    return reply(TO_MANAGER)


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(AssistantState)
    graph.add_node(classify_message)
    graph.add_node(search_knowledge)
    graph.add_node(answer_question)
    graph.add_node(answer_small_talk)
    graph.add_node(hand_over_to_manager)

    graph.add_edge(START, "classify_message")
    graph.add_conditional_edges("classify_message", lambda state: state["message_type"], {
        "knowledge": "search_knowledge",
        "small_talk": "answer_small_talk",
        "manager": "hand_over_to_manager",
    })
    graph.add_edge("search_knowledge", "answer_question")
    graph.add_edge("answer_question", END)
    graph.add_edge("answer_small_talk", END)
    graph.add_edge("hand_over_to_manager", END)
    return graph.compile(checkpointer=checkpointer)


async def ask(graph: CompiledStateGraph, thread_id: str, question: str) -> AskResponse:
    # Чекпоинтер по thread_id подгружает историю диалога и после ответа сохраняет новое состояние
    result = await graph.ainvoke({"messages": [HumanMessage(question)]}, {"configurable": {"thread_id": thread_id}})
    return AskResponse(**result["response"])
