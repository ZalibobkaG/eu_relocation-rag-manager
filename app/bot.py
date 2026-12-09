"""Telegram-бот: клиент пишет боту в личку, бот сохраняет клиента и отвечает через агента (POST /ask сервиса api).

Запуск: сервис bot в docker-compose.yml (python -m app.bot).
"""
import asyncio
import logging
import re

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove, User
from aiogram.utils.chat_action import ChatActionSender

from app.core.config import settings
from app.core.db import session_factory
from app.models.telegram_user import TelegramUser
from app.repositories.clients import get_client_with_payments
from app.repositories.telegram_users import save_telegram_user, save_verified_phone

dispatcher = Dispatcher()

# Кнопка под полем ввода: Telegram присылает номер самого клиента, подтверждённый Telegram
CONTACT_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Поделиться контактом", request_contact=True)]],
    resize_keyboard=True,
)


async def remember_client(client: User) -> TelegramUser:
    async with session_factory() as session:
        return await save_telegram_user(session, {
            "id": client.id,
            "username": client.username,
            "first_name": client.first_name,
            "last_name": client.last_name,
            "language_code": client.language_code,
            "is_premium": bool(client.is_premium),
        })


@dispatcher.message(F.contact)
async def link_contact(message: Message) -> None:
    await remember_client(message.from_user)
    # Контакт можно переслать чужой: подтверждён только свой, у него user_id совпадает с отправителем
    if message.contact.user_id != message.from_user.id:
        await message.answer("Нужен ваш собственный номер: нажмите кнопку «Поделиться контактом».", reply_markup=CONTACT_KEYBOARD)
        return

    # В базе формат «+» и только цифры
    phone = "+" + re.sub(r"\D", "", message.contact.phone_number)
    async with session_factory() as session:
        await save_verified_phone(session, message.from_user.id, phone)
        client = await get_client_with_payments(session, phone)

    if client:
        reply = f"Спасибо, {client.full_name}, номер подтверждён. Теперь можно спрашивать о ваших платежах."
    else:
        reply = "Спасибо, номер сохранён. Договора с этим номером мы не нашли: если он оформлен на другой номер, напишите менеджеру."
    await message.answer(reply, reply_markup=ReplyKeyboardRemove())


@dispatcher.message(F.text)
async def answer_client(message: Message, bot: Bot, http: aiohttp.ClientSession) -> None:
    telegram_user = await remember_client(message.from_user)

    # «печатает…» в чате, пока агент ищет по базе и пишет ответ
    async with ChatActionSender.typing(bot=bot, chat_id=message.chat.id):
        async with http.post(
            f"{settings.api_url}/ask",
            json={"thread_id": f"tg-{message.chat.id}", "question": message.text, "telegram_user_id": message.from_user.id},
        ) as response:
            response.raise_for_status()
            assistant_reply = await response.json()

    # Пока номер не подтверждён, кнопка контакта остаётся под полем ввода
    reply_markup = None if telegram_user.phone_verified else CONTACT_KEYBOARD
    await message.answer(assistant_reply["answer"], reply_markup=reply_markup)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    bot = Bot(settings.telegram_bot_token)
    async with aiohttp.ClientSession() as http:
        # http попадает в обработчики аргументом: одна сессия на всё время работы бота
        await dispatcher.start_polling(bot, http=http)


if __name__ == "__main__":
    asyncio.run(main())
