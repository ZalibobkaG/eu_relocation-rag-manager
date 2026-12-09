"""add hnsw index to chunks

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_chunks_embedding", "chunks", ["embedding"], postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"})


def downgrade() -> None:
    op.drop_index("ix_chunks_embedding", table_name="chunks", postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"})
