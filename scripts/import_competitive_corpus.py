from __future__ import annotations

import json
from typing import Any, cast

from alembic import command
from alembic.config import Config
from backend.app.database import SessionLocal, engine
from backend.app.services.backups import create_backup
from backend.app.services.transfer import import_items
from backend.app.settings import PROJECT_ROOT, get_settings


def main() -> None:
    settings = get_settings()
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")
    backup = create_backup(engine, settings.backup_dir)
    payload = json.loads(
        settings.competitive_knowledge_file.read_text(encoding="utf-8")
    )
    raw_items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(raw_items, list):
        raise RuntimeError("El corpus competitivo no contiene una lista items válida.")
    with SessionLocal() as db:
        result = import_items(db, cast(list[dict[str, Any]], raw_items))
    print(f"Backup previo: {backup.filename}")
    print(
        f"Importación: {result.created} creados, "
        f"{result.skipped} existentes, {len(result.errors)} errores."
    )
    for error in result.errors[:20]:
        print(error)
    if result.errors:
        raise RuntimeError(
            f"La importación terminó con {len(result.errors)} errores."
        )


if __name__ == "__main__":
    main()
