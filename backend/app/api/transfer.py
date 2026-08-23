import json
from pathlib import Path
from typing import Any, cast

from fastapi import APIRouter, Body, HTTPException, Request, Response
from sqlalchemy import select

from backend.app.api.dependencies import DBSession
from backend.app.models import KnowledgeItem
from backend.app.schemas import BackupRead, ImportResult, RestoreRequest
from backend.app.services.backups import (
    BackupError,
    create_backup,
    list_backups,
    restore_backup,
)
from backend.app.services.transfer import (
    full_export_document,
    import_items,
    knowledge_csv,
    review_history_csv,
)
from backend.app.settings import get_settings

router = APIRouter(tags=["data"])


def extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return cast(list[dict[str, Any]], payload)
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return cast(list[dict[str, Any]], payload["items"])
    raise HTTPException(status_code=422, detail="Se esperaba una lista o un objeto con `items`.")


@router.post("/import/json", response_model=ImportResult)
def import_json(db: DBSession, payload: Any = Body(...)) -> ImportResult:
    return import_items(db, extract_items(payload))


@router.post("/import/diagnostic", response_model=ImportResult)
def import_diagnostic(db: DBSession) -> ImportResult:
    seed_path = get_settings().seed_file
    if not seed_path.is_file():
        raise HTTPException(status_code=500, detail="No se encontró el diagnóstico inicial.")
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    return import_items(db, extract_items(payload))


@router.post("/import/competitive", response_model=ImportResult)
def import_competitive_corpus(db: DBSession) -> ImportResult:
    seed_path = get_settings().competitive_knowledge_file
    if not seed_path.is_file():
        raise HTTPException(
            status_code=500,
            detail="No se encontró el corpus competitivo empaquetado.",
        )
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    return import_items(db, extract_items(payload))


@router.get("/export/json")
def export_json(db: DBSession) -> Response:
    content = full_export_document(db)
    return Response(
        content,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="cultura-local-export.json"'},
    )


@router.get("/export/knowledge.csv")
def export_knowledge_csv(db: DBSession) -> Response:
    content = knowledge_csv(db.scalars(select(KnowledgeItem)).all())
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="conocimientos.csv"'},
    )


@router.get("/export/reviews.csv")
def export_reviews_csv(db: DBSession) -> Response:
    content = review_history_csv(db)
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="historial-repasos.csv"'},
    )


@router.get("/backups", response_model=list[BackupRead])
def backups() -> list[BackupRead]:
    return list_backups(get_settings().backup_dir)


@router.post("/backups", response_model=BackupRead, status_code=201)
def backup_database(request: Request) -> BackupRead:
    try:
        return create_backup(request.app.state.engine, get_settings().backup_dir)
    except BackupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/backups/{backup_id}/restore", status_code=204)
def restore_database(
    backup_id: str, data: RestoreRequest, request: Request
) -> Response:
    if data.confirmation != "RESTAURAR":
        raise HTTPException(status_code=422, detail="Escribí RESTAURAR para confirmar.")
    try:
        restore_backup(
            request.app.state.engine,
            Path(get_settings().backup_dir),
            backup_id,
        )
    except BackupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)
