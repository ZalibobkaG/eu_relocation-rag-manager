"""drop clients.telegram_user_id: client is found by verified phone from telegram_users

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-10

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Связь, записанная в момент нажатия кнопки, терялась при перезагрузке клиентов
    # и не появлялась, если клиента добавили позже. Теперь клиента ищем по подтверждённому телефону
    op.drop_column("clients", "telegram_user_id")


def downgrade() -> None:
    op.add_column("clients", sa.Column("telegram_user_id", sa.BigInteger(), sa.ForeignKey("telegram_users.id"), nullable=True, unique=True))
