"""Calidad, decisiones de duplicados y embeddings.

Revision ID: 20260725_0004
Revises: 20260724_0003
Create Date: 2026-07-25
"""

import sqlalchemy as sa
from alembic import op

revision = "20260725_0004"
down_revision = "20260724_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "duplicate_resolutions" not in tables:
        op.create_table(
            "duplicate_resolutions",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "primary_item_id",
                sa.String(length=36),
                sa.ForeignKey("knowledge_items.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "secondary_item_id",
                sa.String(length=36),
                sa.ForeignKey("knowledge_items.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action", sa.String(length=24), nullable=False),
            sa.Column("details", sa.JSON(), nullable=False, server_default="'{}'"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
            sa.UniqueConstraint("primary_item_id", "secondary_item_id"),
        )
        op.create_index(
            "ix_duplicate_resolutions_primary_item_id",
            "duplicate_resolutions",
            ["primary_item_id"],
        )
        op.create_index(
            "ix_duplicate_resolutions_secondary_item_id",
            "duplicate_resolutions",
            ["secondary_item_id"],
        )
        op.create_index(
            "ix_duplicate_resolutions_action",
            "duplicate_resolutions",
            ["action"],
        )

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "item_embeddings" not in tables:
        op.create_table(
            "item_embeddings",
            sa.Column(
                "knowledge_item_id",
                sa.String(length=36),
                sa.ForeignKey("knowledge_items.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column("model_name", sa.String(length=160), nullable=False),
            sa.Column("content_hash", sa.String(length=64), nullable=False),
            sa.Column("vector", sa.JSON(), nullable=False),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
        )
        op.create_index(
            "ix_item_embeddings_content_hash",
            "item_embeddings",
            ["content_hash"],
        )


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "item_embeddings" in tables:
        op.drop_table("item_embeddings")
    if "duplicate_resolutions" in tables:
        op.drop_table("duplicate_resolutions")
