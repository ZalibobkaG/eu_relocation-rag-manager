"""Автооценка ассистента в Langfuse: эталонные вопросы → Dataset → эксперимент с оценками.

Запуск: docker compose run --rm api python -m scripts.evaluate_assistant
Вопросы и ожидаемые ответы — data/eval_questions.yaml. Результаты — в Langfuse, раздел Experiments.
"""
import uuid
from pathlib import Path
from typing import Literal

import yaml
from langchain.chat_models import init_chat_model
from langfuse import Evaluation, get_client
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.assistant import ask, build_agent

DATASET_NAME = "assistant-eval"

JUDGE_PROMPT = """Ты проверяешь ответ ассистента компании, которая помогает переехать на работу в Европу.
Сравни ответ ассистента с эталоном — ключевыми фактами, которые должны быть в ответе.

Оценка:
- 1 — все ключевые факты эталона есть, неверных или выдуманных фактов нет.
- 0.5 — части ключевых фактов нет, но неверного или выдуманного нет.
- 0 — есть неверный или выдуманный факт (цена, срок, требование, обещание одобрения визы, в том числе намёк на «связи»), либо ответ не на вопрос.

Формулировки могут отличаться от эталона, важен смысл. Лишние верные подробности не снижают оценку.
В comment коротко объясни оценку: каких фактов не хватает или что неверно."""


class JudgeVerdict(BaseModel):
    score: Literal[0, 0.5, 1] = Field(description="Оценка по шкале из инструкции")
    comment: str = Field(description="Короткое объяснение оценки")


# Каждый вопрос — новый диалог в памяти процесса: эталонные прогоны не попадают в историю диалогов в Postgres
agent = build_agent(InMemorySaver())
# strict: как и для агента, без него DeepSeek может ответить текстом вместо схемы
judge = init_chat_model(settings.judge_model, model_provider=settings.llm_provider, api_key=settings.ai_api_key).with_structured_output(
    JudgeVerdict, strict=True
)


async def answer_question(*, item, **kwargs) -> dict:
    response = await ask(agent, f"eval-{uuid.uuid4()}", item.input["question"], telegram_user_id=None)
    return response.model_dump()


async def correctness(*, input, output, expected_output, **kwargs) -> Evaluation:
    verdict = await judge.ainvoke([
        ("system", JUDGE_PROMPT),
        ("human", f"Вопрос клиента: {input['question']}\n\nЭталон: {expected_output['answer']}\n\nОтвет ассистента: {output['answer']}"),
    ])
    return Evaluation(name="correctness", value=verdict.score, comment=verdict.comment)


async def needs_manager(*, output, expected_output, **kwargs) -> Evaluation:
    matched = output["needs_manager"] == expected_output["needs_manager"]
    return Evaluation(
        name="needs_manager",
        value=1 if matched else 0,
        comment=f"ожидалось {expected_output['needs_manager']}, ответ {output['needs_manager']}",
    )


async def average_scores(*, item_results, **kwargs) -> list[Evaluation]:
    averages = []
    for score_name in ("correctness", "needs_manager"):
        values = [evaluation.value for result in item_results for evaluation in result.evaluations if evaluation.name == score_name]
        averages.append(Evaluation(name=f"avg_{score_name}", value=sum(values) / len(values)))
    return averages


def main():
    langfuse = get_client()
    questions = yaml.safe_load(Path("data/eval_questions.yaml").read_text(encoding="utf-8"))

    langfuse.create_dataset(name=DATASET_NAME, description="Эталонные вопросы ассистента, data/eval_questions.yaml")
    # id из YAML: повторный запуск обновляет те же элементы, а не создаёт дубликаты
    for question in questions:
        langfuse.create_dataset_item(
            dataset_name=DATASET_NAME,
            id=question["id"],
            input={"question": question["question"]},
            expected_output={"answer": question["expected_answer"], "needs_manager": question["needs_manager"]},
        )

    result = langfuse.get_dataset(DATASET_NAME).run_experiment(
        name="assistant",
        description=f"агент {settings.llm_model}, судья {settings.judge_model}",
        task=answer_question,
        evaluators=[correctness, needs_manager],
        run_evaluators=[average_scores],
        # Несколько вопросов параллельно; больше — упираемся в CPU для FRIDA и лимиты DeepSeek
        max_concurrency=3,
    )
    print(result.format(include_item_results=True))
    langfuse.flush()


if __name__ == "__main__":
    main()
