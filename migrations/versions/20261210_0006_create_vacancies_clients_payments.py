"""create vacancies, clients, payments; client details in telegram_users

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-10

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("telegram_users", sa.Column("full_name", sa.String(), nullable=True))
    op.add_column("telegram_users", sa.Column("phone", sa.String(), nullable=True))
    op.add_column("telegram_users", sa.Column("phone_verified", sa.Boolean(), server_default="false", nullable=False))
    op.create_table(
        "vacancies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("country", sa.String(), nullable=False),
        sa.Column("city", sa.String(), nullable=False),
        sa.Column("profession", sa.String(), nullable=False),
        sa.Column("employer", sa.String(), nullable=False),
        sa.Column("salary_eur", sa.Integer(), nullable=False),
        sa.Column("housing", sa.String(), nullable=False),
        sa.Column("requirements", sa.Text(), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("phone", sa.String(), nullable=False, unique=True),
        sa.Column("telegram_user_id", sa.BigInteger(), sa.ForeignKey("telegram_users.id"), nullable=True, unique=True),
    )
    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("service", sa.String(), nullable=False),
        sa.Column("amount_eur", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("paid_at", sa.Date(), nullable=True),
    )
    op.create_index("ix_payments_client_id", "payments", ["client_id"])


def downgrade() -> None:
    op.drop_table("payments")
    op.drop_table("clients")
    op.drop_table("vacancies")
    op.drop_column("telegram_users", "phone_verified")
    op.drop_column("telegram_users", "phone")
    op.drop_column("telegram_users", "full_name")
