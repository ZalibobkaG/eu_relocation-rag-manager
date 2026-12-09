"""Telegram-бот: клиент пишет боту в личку, бот сохраняет клиента и отвечает через агента (POST /ask сервиса api).

Запуск: сервис bot в docker-compose.yml (python -m app.bot).
"""
import asyncio
import logging

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from app.core.config import settings
from app.core.db import session_factory
from app.repositories.telegram_users import save_telegram_user

dispatcher = Dispatcher()


@dispatcher.message(F.text)
async def answer_client(message: Message, bot: Bot, http: aiohttp.ClientSession) -> None:
    client = message.from_user
    async with session_factory() as session:
        await save_telegram_user(session, {
            "id": client.id,
            "username": client.username,
            "first_name": client.first_name,
            "last_name": client.last_name,
            "language_code": client.language_code,
            "is_premium": bool(client.is_premium),
        })

    # «печатает…» в чате, пока агент ищет по базе и пишет ответ
    async with ChatActionSender.typing(bot=bot, chat_id=message.chat.id):
        async with http.post(
            f"{settings.api_url}/ask",
            json={"thread_id": f"tg-{message.chat.id}", "question": message.text},
        ) as response:
            response.raise_for_status()
            assistant_reply = await response.json()

    await message.answer(assistant_reply["answer"])


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    bot = Bot(settings.telegram_bot_token)
    async with aiohttp.ClientSession() as http:
        # http попадает в обработчики аргументом: одна сессия на всё время работы бота
        await dispatcher.start_polling(bot, http=http)


if __name__ == "__main__":
    asyncio.run(main())
