"""Estado persistente para entrenamiento competitivo.

Revision ID: 20260724_0002
Revises: 20260724_0001
Create Date: 2026-07-24
"""

import sqlalchemy as sa
from alembic import op

revision = "20260724_0002"
down_revision = "20260724_0001"
branch_labels = None
depends_on = None


def _column_names(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    columns = _column_names("study_sessions")
    additions = [
        ("status", sa.String(length=20), "'active'"),
        ("updated_at", sa.DateTime(timezone=True), "CURRENT_TIMESTAMP"),
        ("item_order", sa.JSON(), "'[]'"),
        ("pass_queue", sa.JSON(), "'[]'"),
        ("current_index", sa.Integer(), "0"),
        ("round_number", sa.Integer(), "1"),
        ("time_limit_ms", sa.Integer(), None),
        ("elapsed_ms", sa.Integer(), "0"),
        ("score", sa.Integer(), "0"),
        ("secure_count", sa.Integer(), "0"),
        ("fragile_count", sa.Integer(), "0"),
        ("unknown_count", sa.Integer(), "0"),
    ]
    for name, column_type, default in additions:
        if name not in columns:
            op.add_column(
                "study_sessions",
                sa.Column(name, column_type, nullable=True, server_default=default),
            )

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "game_attempts" not in tables:
        op.create_table(
            "game_attempts",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "session_id",
                sa.String(length=36),
                sa.ForeignKey("study_sessions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "knowledge_item_id",
                sa.String(length=36),
                sa.ForeignKey("knowledge_items.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("challenge_key", sa.String(length=120), nullable=True),
            sa.Column("sequence", sa.Integer(), nullable=False),
            sa.Column("round_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("prompt_snapshot", sa.Text(), nullable=False),
            sa.Column("user_answer", sa.Text(), nullable=False, server_default=""),
            sa.Column("normalized_user_answer", sa.Text(), nullable=False, server_default=""),
            sa.Column("classification", sa.String(length=24), nullable=False),
            sa.Column("cognitive_outcome", sa.String(length=40), nullable=False),
            sa.Column("confidence", sa.Integer(), nullable=True),
            sa.Column("response_time_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("details", sa.JSON(), nullable=False, server_default="'{}'"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.current_timestamp(),
            ),
        )
        op.create_index("ix_game_attempts_session_id", "game_attempts", ["session_id"])
        op.create_index(
            "ix_game_attempts_knowledge_item_id",
            "game_attempts",
            ["knowledge_item_id"],
        )
        op.create_index(
            "ix_game_attempts_cognitive_outcome",
            "game_attempts",
            ["cognitive_outcome"],
        )

    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("study_sessions")}
    if "ix_study_sessions_status" not in indexes:
        op.create_index("ix_study_sessions_status", "study_sessions", ["status"])


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "game_attempts" in tables:
        op.drop_table("game_attempts")
    columns = _column_names("study_sessions")
    for name in [
        "unknown_count",
        "fragile_count",
        "secure_count",
        "score",
        "elapsed_ms",
        "time_limit_ms",
        "round_number",
        "current_index",
        "pass_queue",
        "item_order",
        "updated_at",
        "status",
    ]:
        if name in columns:
            op.drop_column("study_sessions", name)
