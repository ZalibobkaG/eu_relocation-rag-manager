from datetime import datetime

from sqlalchemy import BigInteger, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TelegramUser(Base):
    """Клиент, написавший боту. id в Telegram постоянный, username и имя клиент может сменить — храним последние."""

    __tablename__ = "telegram_users"

    # id в Telegram до 52 бит — в INTEGER не помещается
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None]
    first_name: Mapped[str]
    last_name: Mapped[str | None]
    language_code: Mapped[str | None]
    is_premium: Mapped[bool]
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
