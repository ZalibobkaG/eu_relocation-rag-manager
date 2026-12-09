from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.client import Client


async def get_client_with_payments(session: AsyncSession, phone: str) -> Client | None:
    """Ищет клиента по телефону. Передавать только номер, подтверждённый Telegram (кнопка контакта)."""
    stmt = select(Client).where(Client.phone == phone).options(selectinload(Client.payments))
    return await session.scalar(stmt)
