import csv
import io
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.models import (
    AppSetting,
    Card,
    DuplicateResolution,
    GameAttempt,
    KnowledgeItem,
    KnowledgeRelation,
    ReviewLog,
    StudySession,
    Tag,
)
from backend.app.schemas import ImportResult, ItemCreate, ItemRead
from backend.app.services.items import create_item
from backend.app.services.normalization import normalize_answer


def import_items(db: Session, payload: list[dict[str, Any]]) -> ImportResult:
    created = 0
    skipped = 0
    errors: list[str] = []
    signatures = {
        (normalized_answer, category, prompt)
        for normalized_answer, category, prompt in db.execute(
            select(
                KnowledgeItem.normalized_answer,
                KnowledgeItem.category,
                KnowledgeItem.prompt,
            )
        ).all()
    }
    tag_cache = {
        tag.name: tag for tag in db.scalars(select(Tag)).all()
    }
    pending = 0
    for index, raw in enumerate(payload):
        try:
            raw = dict(raw)
            raw.setdefault("create_card", True)
            data = ItemCreate.model_validate(raw)
            signature = (
                normalize_answer(data.canonical_answer),
                data.category,
                data.prompt,
            )
            if signature in signatures:
                skipped += 1
                continue
            create_item(
                db,
                data,
                commit=False,
                tag_cache=tag_cache,
            )
            signatures.add(signature)
            created += 1
            pending += 1
            if pending >= 250:
                db.commit()
                pending = 0
        except (ValidationError, ValueError) as exc:
            errors.append(f"Elemento {index + 1}: {exc}")
    if pending:
        db.commit()
    return ImportResult(created=created, skipped=skipped, errors=errors)


def export_items(db: Session) -> list[dict[str, Any]]:
    items = db.scalars(
        select(KnowledgeItem).options(
            selectinload(KnowledgeItem.aliases),
            selectinload(KnowledgeItem.sources),
            selectinload(KnowledgeItem.cards),
            selectinload(KnowledgeItem.vocabulary),
        )
    ).all()
    result: list[dict[str, Any]] = []
    for item in items:
        serialized = ItemRead.model_validate(item).model_dump(mode="json")
        serialized.pop("id", None)
        serialized.pop("normalized_answer", None)
        serialized.pop("created_at", None)
        serialized.pop("updated_at", None)
        serialized.pop("cards", None)
        for alias in serialized["aliases"]:
            alias.pop("id", None)
            alias.pop("normalized_alias", None)
        for source in serialized["sources"]:
            source.pop("id", None)
            source.pop("retrieved_at", None)
        if serialized.get("vocabulary"):
            serialized["vocabulary"].pop("knowledge_item_id", None)
        serialized["create_card"] = True
        result.append(serialized)
    return result


def json_export_document(items: list[dict[str, Any]]) -> str:
    return json.dumps(
        {
            "format": "cultura-local",
            "version": 1,
            "exported_at": datetime.now(UTC).isoformat(),
            "items": items,
        },
        ensure_ascii=False,
        indent=2,
    )


def _value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "value"):
        return value.value
    return value


def _row(row: Any, *, exclude: set[str] | None = None) -> dict[str, Any]:
    excluded = exclude or set()
    return {
        column.name: _value(getattr(row, column.name))
        for column in row.__table__.columns
        if column.name not in excluded
    }


def full_export_document(db: Session) -> str:
    return json.dumps(
        {
            "format": "cultura-local",
            "version": 2,
            "exported_at": datetime.now(UTC).isoformat(),
            "items": export_items(db),
            "memory_state": {
                "cards": [_row(row) for row in db.scalars(select(Card)).all()],
                "review_logs": [
                    _row(row) for row in db.scalars(select(ReviewLog)).all()
                ],
                "study_sessions": [
                    _row(row) for row in db.scalars(select(StudySession)).all()
                ],
                "game_attempts": [
                    _row(row) for row in db.scalars(select(GameAttempt)).all()
                ],
                "relations": [
                    _row(row)
                    for row in db.scalars(select(KnowledgeRelation)).all()
                ],
                "duplicate_resolutions": [
                    _row(row)
                    for row in db.scalars(select(DuplicateResolution)).all()
                ],
                "settings": [
                    _row(row) for row in db.scalars(select(AppSetting)).all()
                ],
            },
        },
        ensure_ascii=False,
        indent=2,
    )


def knowledge_csv(items: Iterable[KnowledgeItem]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "kind",
            "title",
            "prompt",
            "canonical_answer",
            "category",
            "difficulty",
            "status",
        ]
    )
    for item in items:
        writer.writerow(
            [
                item.id,
                item.kind,
                item.title,
                item.prompt,
                item.canonical_answer,
                item.category,
                item.difficulty,
                item.status,
            ]
        )
    return output.getvalue()


def review_history_csv(db: Session) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "reviewed_at",
            "item_id",
            "title",
            "category",
            "rating",
            "classification",
            "correct",
            "partial",
            "doubtful",
            "late_recall",
            "response_time_ms",
            "user_answer",
        ]
    )
    rows = db.execute(
        select(ReviewLog, KnowledgeItem)
        .join(Card, Card.id == ReviewLog.card_id)
        .join(KnowledgeItem, KnowledgeItem.id == Card.knowledge_item_id)
        .order_by(ReviewLog.reviewed_at)
    ).all()
    for review, item in rows:
        writer.writerow(
            [
                review.reviewed_at.isoformat(),
                item.id,
                item.title,
                item.category,
                review.rating,
                review.classification,
                review.was_correct,
                review.was_partial,
                review.was_doubtful,
                review.was_late_recall,
                review.response_time_ms,
                review.user_answer,
            ]
        )
    return output.getvalue()
