from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.telegram_user import TelegramUser


async def save_telegram_user(session: AsyncSession, user_fields: dict) -> TelegramUser:
    """Новый клиент — добавляет строку; известный — обновляет username, имя и время последнего сообщения."""
    stmt = insert(TelegramUser).values(**user_fields)
    stmt = stmt.on_conflict_do_update(
        index_elements=[TelegramUser.id],
        set_={**{name: stmt.excluded[name] for name in user_fields if name != "id"}, "last_seen_at": func.now()},
    ).returning(TelegramUser)
    telegram_user = await session.scalar(stmt)
    await session.commit()
    return telegram_user


async def save_stated_details(session: AsyncSession, telegram_user_id: int, full_name: str, phone: str | None) -> None:
    """ФИО и телефон, которые клиент написал текстом. Подтверждённый кнопкой телефон текстом не перезаписывается."""
    user_row = update(TelegramUser).where(TelegramUser.id == telegram_user_id)
    await session.execute(user_row.values(full_name=full_name))
    if phone:
        await session.execute(user_row.where(TelegramUser.phone_verified.is_(False)).values(phone=phone))
    await session.commit()


async def save_verified_phone(session: AsyncSession, telegram_user_id: int, phone: str) -> None:
    await session.execute(update(TelegramUser).where(TelegramUser.id == telegram_user_id).values(phone=phone, phone_verified=True))
    await session.commit()
