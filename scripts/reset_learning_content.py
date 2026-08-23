from __future__ import annotations

import argparse

from backend.app.database import SessionLocal, engine
from backend.app.models import (
    AnswerAlias,
    Card,
    DuplicateResolution,
    GameAttempt,
    GeneratedCandidate,
    GenerationRequest,
    ItemEmbedding,
    KnowledgeItem,
    KnowledgeRelation,
    ReviewLog,
    SourceCache,
    SourceReference,
    StudySession,
    Tag,
    VocabularyDetails,
    item_tags,
)
from backend.app.services.backups import create_backup
from backend.app.settings import get_settings
from sqlalchemy import delete, func, select


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Vacía conocimientos e historial conservando ajustes y backups."
    )
    parser.add_argument("--confirm", required=True)
    args = parser.parse_args()
    if args.confirm != "BORRAR":
        parser.error("Usá --confirm BORRAR para confirmar el reinicio.")
    settings = get_settings()
    backup = create_backup(engine, settings.backup_dir)
    with SessionLocal() as db:
        before = db.scalar(select(func.count(KnowledgeItem.id))) or 0
        for model in (
            ReviewLog,
            GameAttempt,
            StudySession,
            GeneratedCandidate,
            GenerationRequest,
            SourceCache,
            DuplicateResolution,
            ItemEmbedding,
            KnowledgeRelation,
            Card,
            AnswerAlias,
            SourceReference,
            VocabularyDetails,
        ):
            db.execute(delete(model))
        db.execute(delete(item_tags))
        db.execute(delete(KnowledgeItem))
        db.execute(delete(Tag))
        db.commit()
        after = db.scalar(select(func.count(KnowledgeItem.id))) or 0
    print(f"Backup previo: {backup.filename}")
    print(f"Conocimientos eliminados: {before}")
    print(f"Conocimientos restantes: {after}")


if __name__ == "__main__":
    main()
