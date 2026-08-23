"""Adquisición de contenido y bandeja de revisión.

Revision ID: 20260724_0003
Revises: 20260724_0002
Create Date: 2026-07-24
"""

import sqlalchemy as sa
from alembic import op

revision = "20260724_0003"
down_revision = "20260724_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "generation_requests" not in tables:
        op.create_table(
            "generation_requests",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("original_text", sa.Text(), nullable=False),
            sa.Column("spec", sa.JSON(), nullable=False, server_default="'{}'"),
            sa.Column("provider", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("requested_count", sa.Integer(), nullable=False),
            sa.Column("generated_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("errors", sa.JSON(), nullable=False, server_default="'[]'"),
            sa.Column("model_name", sa.String(length=160), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index(
            "ix_generation_requests_status", "generation_requests", ["status"]
        )

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "generated_candidates" not in tables:
        op.create_table(
            "generated_candidates",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "generation_request_id",
                sa.String(length=36),
                sa.ForeignKey("generation_requests.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("source_provider", sa.String(length=40), nullable=False),
            sa.Column("kind", sa.String(length=24), nullable=False),
            sa.Column("language", sa.String(length=12), nullable=False),
            sa.Column("title", sa.String(length=240), nullable=False),
            sa.Column("prompt", sa.Text(), nullable=False),
            sa.Column("canonical_answer", sa.Text(), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
            sa.Column("category", sa.String(length=100), nullable=False),
            sa.Column("subcategory", sa.String(length=100), nullable=True),
            sa.Column("difficulty", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False),
            sa.Column("verification_level", sa.String(length=24), nullable=False),
            sa.Column("aliases", sa.JSON(), nullable=False, server_default="'[]'"),
            sa.Column("sources", sa.JSON(), nullable=False, server_default="'[]'"),
            sa.Column("vocabulary", sa.JSON(), nullable=True),
            sa.Column("canonical_entity_id", sa.String(length=120), nullable=True),
            sa.Column("volatile", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("valid_as_of", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "generated_by_llm", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("translated", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column(
                "duplicate_candidates", sa.JSON(), nullable=False, server_default="'[]'"
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "promoted_item_id",
                sa.String(length=36),
                sa.ForeignKey("knowledge_items.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.create_index(
            "ix_generated_candidates_generation_request_id",
            "generated_candidates",
            ["generation_request_id"],
        )
        op.create_index(
            "ix_generated_candidates_source_provider",
            "generated_candidates",
            ["source_provider"],
        )
        op.create_index(
            "ix_generated_candidates_category", "generated_candidates", ["category"]
        )
        op.create_index(
            "ix_generated_candidates_status", "generated_candidates", ["status"]
        )
        op.create_index(
            "ix_generated_candidates_canonical_entity_id",
            "generated_candidates",
            ["canonical_entity_id"],
        )

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "source_cache" not in tables:
        op.create_table(
            "source_cache",
            sa.Column("cache_key", sa.String(length=64), primary_key=True),
            sa.Column("provider", sa.String(length=40), nullable=False),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_source_cache_provider", "source_cache", ["provider"])
        op.create_index("ix_source_cache_expires_at", "source_cache", ["expires_at"])


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "source_cache" in tables:
        op.drop_table("source_cache")
    if "generated_candidates" in tables:
        op.drop_table("generated_candidates")
    if "generation_requests" in tables:
        op.drop_table("generation_requests")
