"""Add scheduling fields to dictionary sense progress."""
import sqlalchemy as sa
from alembic import op

revision = "20260822_0006"
down_revision = "20260822_0005"
branch_labels = None
depends_on = None

def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("dictionary_sense_progress")}
    if "fsrs_state" not in columns:
        op.add_column("dictionary_sense_progress", sa.Column("fsrs_state", sa.Text(), nullable=False, server_default="new"))
    if "due_at" not in columns:
        op.add_column("dictionary_sense_progress", sa.Column("due_at", sa.DateTime(timezone=True), nullable=True))
        op.create_index("ix_dictionary_sense_progress_due_at", "dictionary_sense_progress", ["due_at"])

def downgrade() -> None:
    op.drop_index("ix_dictionary_sense_progress_due_at", table_name="dictionary_sense_progress")
    op.drop_column("dictionary_sense_progress", "due_at")
    op.drop_column("dictionary_sense_progress", "fsrs_state")
