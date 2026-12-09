from datetime import date

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Client(Base):
    """Клиент компании (договор, платежи). С Telegram связывается по телефону: клиента ищем по номеру,
    который пользователь подтвердил кнопкой «Поделиться контактом» (telegram_users.phone при phone_verified)."""

    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str]
    phone: Mapped[str] = mapped_column(unique=True)  # +77001234567: «+» и только цифры
    payments: Mapped[list["Payment"]] = relationship(order_by="Payment.due_date")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    service: Mapped[str]  # «Рабочая виза», «ВНЖ», ...
    amount_eur: Mapped[int]
    status: Mapped[str]  # paid — оплачен, pending — ждёт оплаты
    due_date: Mapped[date]
    paid_at: Mapped[date | None]
