"""Esquema inicial del sistema de memoria.

Revision ID: 20260724_0001
Revises:
Create Date: 2026-07-24
"""

from alembic import op
from backend.app.database import Base

revision = "20260724_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "sqlite":
        op.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_items_fts USING fts5(
                title, prompt, canonical_answer, explanation, category,
                content='knowledge_items', content_rowid='rowid',
                tokenize='unicode61 remove_diacritics 2'
            )
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS knowledge_items_ai AFTER INSERT ON knowledge_items BEGIN
              INSERT INTO knowledge_items_fts(
                rowid, title, prompt, canonical_answer, explanation, category
              ) VALUES (
                new.rowid, new.title, new.prompt, new.canonical_answer,
                new.explanation, new.category
              );
            END
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS knowledge_items_ad AFTER DELETE ON knowledge_items BEGIN
              INSERT INTO knowledge_items_fts(
                knowledge_items_fts, rowid, title, prompt, canonical_answer,
                explanation, category
              ) VALUES (
                'delete', old.rowid, old.title, old.prompt, old.canonical_answer,
                old.explanation, old.category
              );
            END
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS knowledge_items_au AFTER UPDATE ON knowledge_items BEGIN
              INSERT INTO knowledge_items_fts(
                knowledge_items_fts, rowid, title, prompt, canonical_answer,
                explanation, category
              ) VALUES (
                'delete', old.rowid, old.title, old.prompt, old.canonical_answer,
                old.explanation, old.category
              );
              INSERT INTO knowledge_items_fts(
                rowid, title, prompt, canonical_answer, explanation, category
              ) VALUES (
                new.rowid, new.title, new.prompt, new.canonical_answer,
                new.explanation, new.category
              );
            END
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS knowledge_items_au")
        op.execute("DROP TRIGGER IF EXISTS knowledge_items_ad")
        op.execute("DROP TRIGGER IF EXISTS knowledge_items_ai")
        op.execute("DROP TABLE IF EXISTS knowledge_items_fts")
    Base.metadata.drop_all(bind=bind)
