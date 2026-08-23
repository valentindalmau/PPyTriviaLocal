from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.base import ExecutableOption

from backend.app.api.dependencies import DBSession
from backend.app.models import (
    AnswerAlias,
    Card,
    ItemKind,
    ItemStatus,
    KnowledgeItem,
    SourceReference,
)
from backend.app.schemas import (
    AliasCreate,
    AliasRead,
    CardRead,
    ItemCreate,
    ItemList,
    ItemRead,
    ItemUpdate,
    SourceCreate,
    SourceRead,
)
from backend.app.services.items import (
    add_alias,
    create_item,
    regenerate_cards,
    update_item,
)

router = APIRouter(prefix="/items", tags=["library"])


def item_options() -> tuple[ExecutableOption, ...]:
    return (
        selectinload(KnowledgeItem.aliases),
        selectinload(KnowledgeItem.sources),
        selectinload(KnowledgeItem.cards),
        selectinload(KnowledgeItem.vocabulary),
        selectinload(KnowledgeItem.tags),
    )


def get_item_or_404(db: DBSession, item_id: str) -> KnowledgeItem:
    item = db.scalar(
        select(KnowledgeItem).where(KnowledgeItem.id == item_id).options(*item_options())
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Conocimiento no encontrado")
    return item


@router.get("", response_model=ItemList)
def list_items(
    db: DBSession,
    q: str | None = None,
    item_status: Annotated[ItemStatus | None, Query(alias="status")] = None,
    kind: ItemKind | None = None,
    category: str | None = None,
    difficulty: int | None = Query(default=None, ge=1, le=5),
    source: str | None = None,
    volatile: bool | None = None,
    without_source: bool | None = None,
    study_state: Literal["new", "reviewed"] | None = None,
    created_after: datetime | None = None,
    limit: int = Query(default=30, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ItemList:
    filters = []
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                KnowledgeItem.title.ilike(pattern),
                KnowledgeItem.prompt.ilike(pattern),
                KnowledgeItem.canonical_answer.ilike(pattern),
            )
        )
    if item_status:
        filters.append(KnowledgeItem.status == item_status)
    if kind:
        filters.append(KnowledgeItem.kind == kind)
    if category:
        filters.append(KnowledgeItem.category == category)
    if difficulty:
        filters.append(KnowledgeItem.difficulty == difficulty)
    if source:
        filters.append(
            KnowledgeItem.sources.any(
                SourceReference.provider.ilike(f"%{source.strip()}%")
            )
        )
    if volatile is not None:
        filters.append(KnowledgeItem.volatile == volatile)
    if without_source is True:
        filters.append(~KnowledgeItem.sources.any())
    if without_source is False:
        filters.append(KnowledgeItem.sources.any())
    if study_state == "new":
        filters.append(
            KnowledgeItem.cards.any(Card.last_reviewed_at.is_(None))
        )
    elif study_state == "reviewed":
        filters.append(
            KnowledgeItem.cards.any(Card.last_reviewed_at.is_not(None))
        )
    if created_after:
        filters.append(KnowledgeItem.created_at >= created_after)

    total = db.scalar(select(func.count(KnowledgeItem.id)).where(*filters)) or 0
    items = db.scalars(
        select(KnowledgeItem)
        .where(*filters)
        .options(*item_options())
        .order_by(KnowledgeItem.updated_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return ItemList(items=list(items), total=total, limit=limit, offset=offset)


@router.post("", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_knowledge_item(data: ItemCreate, db: DBSession) -> KnowledgeItem:
    return create_item(db, data)


@router.get("/{item_id}", response_model=ItemRead)
def read_item(item_id: str, db: DBSession) -> KnowledgeItem:
    return get_item_or_404(db, item_id)


@router.patch("/{item_id}", response_model=ItemRead)
def patch_item(item_id: str, data: ItemUpdate, db: DBSession) -> KnowledgeItem:
    item = get_item_or_404(db, item_id)
    return update_item(db, item, data)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_item(item_id: str, db: DBSession) -> Response:
    item = get_item_or_404(db, item_id)
    item.status = ItemStatus.archived
    for card in item.cards:
        card.active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{item_id}/aliases", response_model=AliasRead, status_code=201)
def create_alias(item_id: str, data: AliasCreate, db: DBSession) -> AnswerAlias:
    item = get_item_or_404(db, item_id)
    return add_alias(db, item, data.alias, data.is_preferred)


@router.post("/{item_id}/sources", response_model=SourceRead, status_code=201)
def create_source(
    item_id: str, data: SourceCreate, db: DBSession
) -> SourceReference:
    get_item_or_404(db, item_id)
    source = SourceReference(
        knowledge_item_id=item_id,
        **data.model_dump(mode="json"),
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.post("/{item_id}/cards/regenerate", response_model=CardRead)
def regenerate_item_cards(item_id: str, db: DBSession) -> object:
    item = get_item_or_404(db, item_id)
    return regenerate_cards(db, item)
