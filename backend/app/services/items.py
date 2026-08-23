from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    AnswerAlias,
    Card,
    ItemStatus,
    KnowledgeItem,
    SourceReference,
    Tag,
    VocabularyDetails,
)
from backend.app.schemas import ItemCreate, ItemUpdate
from backend.app.services.normalization import normalize_answer
from backend.app.services.scheduler import FSRSReviewScheduler


class ItemNotFoundError(LookupError):
    pass


def _tags(
    db: Session,
    names: Iterable[str],
    cache: dict[str, Tag] | None = None,
) -> list[Tag]:
    result: list[Tag] = []
    for raw_name in names:
        name = raw_name.strip().casefold()
        if not name:
            continue
        tag = cache.get(name) if cache is not None else None
        if tag is None:
            tag = db.scalar(select(Tag).where(Tag.name == name))
        if tag is None:
            tag = Tag(name=name)
            db.add(tag)
        if cache is not None:
            cache[name] = tag
        result.append(tag)
    return result


def create_item(
    db: Session,
    data: ItemCreate,
    *,
    commit: bool = True,
    tag_cache: dict[str, Tag] | None = None,
) -> KnowledgeItem:
    values = data.model_dump(
        exclude={"aliases", "sources", "tags", "vocabulary", "create_card"},
        mode="python",
    )
    values["normalized_answer"] = normalize_answer(data.canonical_answer)
    item = KnowledgeItem(**values)
    item.aliases = [
        AnswerAlias(
            alias=alias.alias,
            normalized_alias=normalize_answer(alias.alias),
            is_preferred=alias.is_preferred,
        )
        for alias in data.aliases
    ]
    item.sources = [
        SourceReference(**source.model_dump(mode="json")) for source in data.sources
    ]
    item.tags = _tags(db, data.tags, tag_cache)
    if data.vocabulary:
        item.vocabulary = VocabularyDetails(**data.vocabulary.model_dump())
    db.add(item)
    db.flush()
    if data.create_card:
        generate_card(db, item)
    if commit:
        db.commit()
        db.refresh(item)
    else:
        db.flush()
    return item


def update_item(db: Session, item: KnowledgeItem, data: ItemUpdate) -> KnowledgeItem:
    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(item, field, value)
    if data.canonical_answer is not None:
        item.normalized_answer = normalize_answer(data.canonical_answer)
    if data.status is not None:
        for card in item.cards:
            card.active = data.status == ItemStatus.verified
    db.commit()
    db.refresh(item)
    return item


def generate_card(
    db: Session,
    item: KnowledgeItem,
    *,
    front: str | None = None,
    back: str | None = None,
) -> Card:
    scheduler = FSRSReviewScheduler()
    state, due_at = scheduler.new_card()
    card = Card(
        knowledge_item_id=item.id,
        front=front or item.prompt,
        back=back or item.canonical_answer,
        active=item.status == ItemStatus.verified,
        fsrs_state=state,
        due_at=due_at,
    )
    db.add(card)
    return card


def regenerate_cards(db: Session, item: KnowledgeItem) -> Card:
    for card in item.cards:
        card.active = False
    card = generate_card(db, item)
    db.commit()
    db.refresh(card)
    return card


def add_alias(db: Session, item: KnowledgeItem, alias: str, is_preferred: bool) -> AnswerAlias:
    normalized = normalize_answer(alias)
    existing = db.scalar(
        select(AnswerAlias).where(
            AnswerAlias.knowledge_item_id == item.id,
            AnswerAlias.normalized_alias == normalized,
        )
    )
    if existing:
        return existing
    result = AnswerAlias(
        knowledge_item_id=item.id,
        alias=alias,
        normalized_alias=normalized,
        is_preferred=is_preferred,
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result
