"""Elimina los conocimientos empaquetados que ya no están en el corpus.

La importación del corpus es aditiva: reconstruirlo con mejores filtros deja en
la base los ítems de la versión anterior. Este script borra únicamente los que
vinieron de un corpus empaquetado y hoy no figuran en él, conservando el
contenido creado a mano y todo el historial de lo que sobrevive.

Siempre crea un backup antes de borrar y por defecto no modifica nada.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.app.database import SessionLocal, engine
from backend.app.models import (
    AnswerAlias,
    Card,
    DuplicateResolution,
    GameAttempt,
    ItemEmbedding,
    KnowledgeItem,
    KnowledgeRelation,
    ReviewLog,
    SourceReference,
    VocabularyDetails,
    item_tags,
)
from backend.app.services.backups import create_backup
from backend.app.settings import get_settings
from sqlalchemy import delete, select

# Prefijos de identificador que marcan contenido empaquetado. Lo que no empieza
# con uno de estos lo cargó una persona y no se toca.
PACKAGED_PREFIXES = ("wikcionario:", "wikidata:", "opentdb-")


def packaged_ids(corpus: Path) -> set[str]:
    payload = json.loads(corpus.read_text(encoding="utf-8"))
    return {
        str(item["canonical_entity_id"])
        for item in payload["items"]
        if item.get("canonical_entity_id")
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Borra ítems de corpus empaquetados que ya no forman parte del corpus."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Ejecuta el borrado. Sin esta bandera solo informa.",
    )
    args = parser.parse_args()
    settings = get_settings()
    current = packaged_ids(settings.competitive_knowledge_file)

    with SessionLocal() as db:
        rows = db.execute(
            select(
                KnowledgeItem.id,
                KnowledgeItem.canonical_entity_id,
                KnowledgeItem.canonical_answer,
            )
        ).all()
        stale = [
            row
            for row in rows
            if row.canonical_entity_id
            and row.canonical_entity_id.startswith(PACKAGED_PREFIXES)
            and row.canonical_entity_id not in current
        ]
        stale_ids = [row.id for row in stale]
        print(f"Conocimientos en la base: {len(rows)}")
        print(f"Del corpus actual: {len(current)}")
        print(f"Empaquetados obsoletos: {len(stale_ids)}")
        if stale:
            muestra = ", ".join(row.canonical_answer for row in stale[:12])
            print(f"Ejemplos: {muestra}")
        if not stale_ids:
            print("No hay nada que borrar.")
            return
        if not args.apply:
            print("Simulación: volvé a ejecutar con --apply para borrar.")
            return

        backup = create_backup(engine, settings.backup_dir)
        print(f"Backup previo: {backup.filename}")

        card_ids = [
            row[0]
            for row in db.execute(
                select(Card.id).where(Card.knowledge_item_id.in_(stale_ids))
            ).all()
        ]
        if card_ids:
            db.execute(delete(ReviewLog).where(ReviewLog.card_id.in_(card_ids)))
        db.execute(delete(GameAttempt).where(GameAttempt.knowledge_item_id.in_(stale_ids)))
        db.execute(delete(Card).where(Card.knowledge_item_id.in_(stale_ids)))
        db.execute(delete(AnswerAlias).where(AnswerAlias.knowledge_item_id.in_(stale_ids)))
        db.execute(
            delete(SourceReference).where(SourceReference.knowledge_item_id.in_(stale_ids))
        )
        db.execute(
            delete(VocabularyDetails).where(VocabularyDetails.knowledge_item_id.in_(stale_ids))
        )
        db.execute(delete(ItemEmbedding).where(ItemEmbedding.knowledge_item_id.in_(stale_ids)))
        db.execute(
            delete(KnowledgeRelation).where(
                KnowledgeRelation.source_item_id.in_(stale_ids)
                | KnowledgeRelation.target_item_id.in_(stale_ids)
            )
        )
        db.execute(
            delete(DuplicateResolution).where(
                DuplicateResolution.primary_item_id.in_(stale_ids)
                | DuplicateResolution.secondary_item_id.in_(stale_ids)
            )
        )
        db.execute(delete(item_tags).where(item_tags.c.knowledge_item_id.in_(stale_ids)))
        db.execute(delete(KnowledgeItem).where(KnowledgeItem.id.in_(stale_ids)))
        db.commit()
        remaining = len(db.execute(select(KnowledgeItem.id)).all())
        print(f"Borrados: {len(stale_ids)}")
        print(f"Conocimientos restantes: {remaining}")


if __name__ == "__main__":
    main()
