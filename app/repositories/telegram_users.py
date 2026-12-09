from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.telegram_user import TelegramUser


async def save_telegram_user(session: AsyncSession, user_fields: dict) -> None:
    """Новый клиент — добавляет строку; известный — обновляет username, имя и время последнего сообщения."""
    stmt = insert(TelegramUser).values(**user_fields)
    stmt = stmt.on_conflict_do_update(
        index_elements=[TelegramUser.id],
        set_={**{name: stmt.excluded[name] for name in user_fields if name != "id"}, "last_seen_at": func.now()},
    )
    await session.execute(stmt)
    await session.commit()
