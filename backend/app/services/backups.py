import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine

from backend.app.schemas import BackupRead

_BACKUP_PATTERN = re.compile(r"^cultura-local-(\d{8}T\d{6}\d{6}Z)\.db$")


class BackupError(RuntimeError):
    pass


def _database_path(engine: Engine) -> Path:
    database = engine.url.database
    if not database or database == ":memory:":
        raise BackupError("Los backups requieren una base SQLite almacenada en un archivo.")
    return Path(database).resolve()


def create_backup(engine: Engine, backup_dir: Path) -> BackupRead:
    source_path = _database_path(engine)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    destination = backup_dir / f"cultura-local-{stamp}.db"
    with sqlite3.connect(source_path) as source, sqlite3.connect(destination) as target:
        source.backup(target)
    stat = destination.stat()
    return BackupRead(
        id=destination.stem,
        filename=destination.name,
        created_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
        size_bytes=stat.st_size,
    )


def list_backups(backup_dir: Path) -> list[BackupRead]:
    if not backup_dir.exists():
        return []
    backups: list[BackupRead] = []
    for path in backup_dir.glob("cultura-local-*.db"):
        if not _BACKUP_PATTERN.match(path.name):
            continue
        stat = path.stat()
        backups.append(
            BackupRead(
                id=path.stem,
                filename=path.name,
                created_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
                size_bytes=stat.st_size,
            )
        )
    return sorted(backups, key=lambda backup: backup.created_at, reverse=True)


def restore_backup(engine: Engine, backup_dir: Path, backup_id: str) -> None:
    if not re.fullmatch(r"cultura-local-\d{8}T\d{12}Z", backup_id):
        raise BackupError("Identificador de backup inválido.")
    source_path = (backup_dir / f"{backup_id}.db").resolve()
    if source_path.parent != backup_dir.resolve() or not source_path.is_file():
        raise BackupError("El backup solicitado no existe.")
    destination_path = _database_path(engine)
    engine.dispose()
    with sqlite3.connect(source_path) as source, sqlite3.connect(destination_path) as target:
        source.backup(target)
