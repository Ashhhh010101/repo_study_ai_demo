"""Add pgvector retrieval index.

Revision ID: 20260821_0002
Revises: 20260821_0001
"""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "20260821_0002"
down_revision = "20260821_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.create_table(
            "retrieval_vectors",
            sa.Column("chunk_id", sa.Integer(), sa.ForeignKey("code_chunks.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("project_id", sa.Integer(), nullable=False),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("embedding", Vector(), nullable=False),
        )
        op.create_index("ix_retrieval_vectors_project_id", "retrieval_vectors", ["project_id"])


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.drop_table("retrieval_vectors")
