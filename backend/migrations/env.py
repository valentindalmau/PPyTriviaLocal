from logging.config import fileConfig

from alembic import context
from backend.app.database import Base
from backend.app.models import (
    AnswerAlias,
    AppSetting,
    Card,
    KnowledgeItem,
    KnowledgeRelation,
    ReviewLog,
    SourceReference,
    StudySession,
    Tag,
    VocabularyDetails,
)
from backend.app.settings import get_settings

_MODELS = (
    AnswerAlias,
    AppSetting,
    Card,
    KnowledgeItem,
    KnowledgeRelation,
    ReviewLog,
    SourceReference,
    StudySession,
    Tag,
    VocabularyDetails,
)

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url)
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    from sqlalchemy import engine_from_config, pool

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
