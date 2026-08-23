from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from backend.app.settings import get_settings
from sqlalchemy import create_engine, inspect


def test_upgrade_from_empty_database_creates_schema_and_fts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "migration.db"
    monkeypatch.setenv("CULTURA_DATABASE_URL", f"sqlite:///{database.as_posix()}")
    get_settings.cache_clear()
    try:
        command.upgrade(Config("alembic.ini"), "head")
        engine = create_engine(f"sqlite:///{database.as_posix()}")
        tables = set(inspect(engine).get_table_names())
        assert {"knowledge_items", "cards", "review_logs", "alembic_version"} <= tables
        with engine.connect() as connection:
            fts = connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE name = 'knowledge_items_fts'"
            ).scalar_one()
            revision = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
        assert fts == "knowledge_items_fts"
        assert "game_attempts" in tables
        assert {"generation_requests", "generated_candidates", "source_cache"} <= tables
        assert {"duplicate_resolutions", "item_embeddings"} <= tables
        assert revision == "20260822_0006"
        engine.dispose()
    finally:
        get_settings.cache_clear()
