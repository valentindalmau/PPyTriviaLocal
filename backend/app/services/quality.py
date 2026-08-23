from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from itertools import combinations

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, selectinload

from backend.app.models import (
    AnswerAlias,
    AppSetting,
    Card,
    CardType,
    CognitiveOutcome,
    DuplicateAction,
    DuplicateResolution,
    GameAttempt,
    GeneratedCandidate,
    ItemEmbedding,
    ItemKind,
    ItemStatus,
    KnowledgeItem,
    KnowledgeRelation,
    ReviewLog,
    SourceReference,
)
from backend.app.quality_schemas import (
    DifficultyPerformance,
    DuplicatePair,
    DuplicateResolutionRequest,
    DuplicateSignal,
    EmbeddingRefreshResult,
    QualityItem,
    QualityOverview,
    QualityRecommendation,
    RelationRead,
    ReviewHistoryEntry,
    WeakCategory,
    WeeklyPerformance,
)
from backend.app.services.items import generate_card
from backend.app.services.normalization import normalize_answer
from backend.app.services.ollama import OllamaError, OllamaLLMProvider
from backend.app.services.scheduler import FSRSReviewScheduler
from backend.app.settings import get_settings


class QualityError(RuntimeError):
    pass


def stale_cutoff(db: Session) -> datetime:
    settings = db.get(AppSetting, "study")
    days = (
        int(settings.value.get("volatile_max_age_days", 90))
        if settings
        else 90
    )
    return datetime.now(UTC) - timedelta(days=days)


def quality_item(item: KnowledgeItem) -> QualityItem:
    return QualityItem(
        id=item.id,
        title=item.title,
        prompt=item.prompt,
        canonical_answer=item.canonical_answer,
        category=item.category,
        difficulty=item.difficulty,
        kind=item.kind,
        volatile=item.volatile,
        valid_as_of=item.valid_as_of,
    )


def _pair_key(first_id: str, second_id: str) -> tuple[str, str]:
    first, second = sorted((first_id, second_id))
    return first, second


def _cosine(first: list[float], second: list[float]) -> float:
    if len(first) != len(second) or not first:
        return 0
    dot = sum(a * b for a, b in zip(first, second, strict=True))
    first_norm = math.sqrt(sum(value * value for value in first))
    second_norm = math.sqrt(sum(value * value for value in second))
    if not first_norm or not second_norm:
        return 0
    return dot / (first_norm * second_norm)


def duplicate_pairs(db: Session, limit: int = 500) -> list[DuplicatePair]:
    items = list(
        db.scalars(
            select(KnowledgeItem)
            .where(KnowledgeItem.status != ItemStatus.archived)
            .options(selectinload(KnowledgeItem.sources))
            .order_by(KnowledgeItem.created_at)
        ).all()
    )
    resolved = {
        _pair_key(row.primary_item_id, row.secondary_item_id)
        for row in db.scalars(select(DuplicateResolution)).all()
    }
    embeddings = {
        row.knowledge_item_id: row
        for row in db.scalars(select(ItemEmbedding)).all()
    }
    by_id = {item.id: item for item in items}
    signals_by_pair: dict[tuple[str, str], list[DuplicateSignal]] = defaultdict(
        list
    )

    def add_signal(
        first_id: str, second_id: str, reason: str, score: float
    ) -> None:
        pair = _pair_key(first_id, second_id)
        if pair in resolved or first_id == second_id:
            return
        signals = signals_by_pair[pair]
        if any(signal.reason == reason for signal in signals):
            return
        signals.append(
            DuplicateSignal(reason=reason, score=round(score, 3))
        )

    entity_buckets: dict[str, list[str]] = defaultdict(list)
    external_buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    prompt_buckets: dict[str, list[str]] = defaultdict(list)
    prompts: dict[str, str] = {}
    titles: dict[str, str] = {}
    item_tokens: dict[str, set[str]] = {}
    token_frequency: Counter[str] = Counter()
    ignored_tokens = {
        "cual",
        "cuales",
        "quien",
        "quienes",
        "donde",
        "cuando",
        "como",
        "esta",
        "este",
        "estos",
        "estas",
        "pertenece",
        "provincia",
        "argentina",
        "documento",
        "numero",
        "obra",
        "artista",
        "elemento",
        "simbolo",
        "recibio",
        "premio",
        "nobel",
    }
    for item in items:
        if item.canonical_entity_id:
            entity_buckets[item.canonical_entity_id].append(item.id)
        for source in item.sources:
            if source.external_id:
                external_buckets[
                    (source.provider.casefold(), source.external_id)
                ].append(item.id)
        prompt = normalize_answer(item.prompt)
        title = normalize_answer(item.title)
        prompts[item.id] = prompt
        titles[item.id] = title
        prompt_buckets[prompt].append(item.id)
        tokens = {
            token
            for token in f"{title} {prompt}".split()
            if len(token) >= 4 and token not in ignored_tokens
        }
        item_tokens[item.id] = tokens
        token_frequency.update(tokens)

    for buckets, reason, score in (
        (entity_buckets.values(), "entity_id", 1.0),
        (external_buckets.values(), "external_id", 1.0),
        (prompt_buckets.values(), "prompt", 0.95),
    ):
        for bucket in buckets:
            if 1 < len(bucket) <= 30:
                for first_id, second_id in combinations(bucket, 2):
                    add_signal(first_id, second_id, reason, score)

    token_buckets: dict[str, list[str]] = defaultdict(list)
    for item_id, tokens in item_tokens.items():
        for token in tokens:
            if token_frequency[token] <= 40:
                token_buckets[token].append(item_id)
    text_candidates: set[tuple[str, str]] = set()
    for bucket in token_buckets.values():
        if 1 < len(bucket) <= 40:
            text_candidates.update(
                _pair_key(first_id, second_id)
                for first_id, second_id in combinations(bucket, 2)
            )
    for first_id, second_id in text_candidates:
        if (first_id, second_id) in resolved:
            continue
        first = by_id[first_id]
        second = by_id[second_id]
        if first.category != second.category:
            continue
        prompt_similarity = SequenceMatcher(
            None, prompts[first_id], prompts[second_id]
        ).ratio()
        title_similarity = SequenceMatcher(
            None, titles[first_id], titles[second_id]
        ).ratio()
        rare_shared = {
            token
            for token in item_tokens[first_id] & item_tokens[second_id]
            if token_frequency[token] <= 40
        }
        text_context = title_similarity >= 0.75 or len(rare_shared) >= 3
        answer_context = title_similarity >= 0.6 or len(rare_shared) >= 2
        if prompt_similarity >= 0.88 and text_context:
            add_signal(
                first_id,
                second_id,
                "text_similarity",
                prompt_similarity,
            )
        if (
            first.normalized_answer == second.normalized_answer
            and answer_context
        ):
            add_signal(first_id, second_id, "answer_category", 0.95)

    embedding_buckets: dict[tuple[str, tuple[bool, ...]], list[str]] = (
        defaultdict(list)
    )
    for item_id, embedding in embeddings.items():
        signature = tuple(value >= 0 for value in embedding.vector[:12])
        embedding_buckets[(embedding.model_name, signature)].append(item_id)
    for bucket in embedding_buckets.values():
        if not 1 < len(bucket) <= 80:
            continue
        for first_id, second_id in combinations(bucket, 2):
            similarity = _cosine(
                embeddings[first_id].vector, embeddings[second_id].vector
            )
            if similarity >= 0.88:
                add_signal(first_id, second_id, "embedding", similarity)

    pairs = [
        DuplicatePair(
            first=quality_item(by_id[first_id]),
            second=quality_item(by_id[second_id]),
            signals=signals,
            best_score=max(signal.score for signal in signals),
        )
        for (first_id, second_id), signals in signals_by_pair.items()
    ]
    return sorted(
        pairs, key=lambda pair: pair.best_score, reverse=True
    )[:limit]


def _content(item: KnowledgeItem) -> str:
    return "\n".join(
        [item.title, item.prompt, item.canonical_answer, item.explanation]
    )


def refresh_embeddings(
    db: Session, model: str | None, limit: int
) -> EmbeddingRefreshResult:
    setting = db.get(AppSetting, "study")
    configured = (
        str(setting.value.get("ollama_embedding_model", "")) if setting else ""
    )
    selected_model = model or configured
    if not selected_model:
        raise QualityError("Elegí un modelo de embeddings en Ajustes.")
    items = list(
        db.scalars(
            select(KnowledgeItem)
            .where(KnowledgeItem.status != ItemStatus.archived)
            .order_by(KnowledgeItem.updated_at.desc())
            .limit(limit)
        ).all()
    )
    pending: list[tuple[KnowledgeItem, str, str]] = []
    cached = 0
    for item in items:
        content = _content(item)
        content_hash = hashlib.sha256(content.encode()).hexdigest()
        existing = db.get(ItemEmbedding, item.id)
        if (
            existing
            and existing.model_name == selected_model
            and existing.content_hash == content_hash
        ):
            cached += 1
        else:
            pending.append((item, content, content_hash))
    provider = OllamaLLMProvider(
        get_settings().ollama_url, get_settings().ollama_timeout_seconds
    )
    embedded = 0
    try:
        for start in range(0, len(pending), 20):
            batch = pending[start : start + 20]
            vectors = provider.embed(
                [content for _, content, _ in batch], selected_model
            )
            for (item, _, content_hash), vector in zip(
                batch, vectors, strict=True
            ):
                existing = db.get(ItemEmbedding, item.id)
                if existing:
                    existing.model_name = selected_model
                    existing.content_hash = content_hash
                    existing.vector = vector
                else:
                    db.add(
                        ItemEmbedding(
                            knowledge_item_id=item.id,
                            model_name=selected_model,
                            content_hash=content_hash,
                            vector=vector,
                        )
                    )
                embedded += 1
        db.commit()
    except OllamaError as exc:
        db.rollback()
        raise QualityError(str(exc)) from exc
    return EmbeddingRefreshResult(
        model=selected_model, embedded=embedded, cached=cached
    )


def _relation(
    db: Session, source_id: str, target_id: str, relation_type: str
) -> KnowledgeRelation:
    existing = db.scalar(
        select(KnowledgeRelation).where(
            KnowledgeRelation.source_item_id == source_id,
            KnowledgeRelation.target_item_id == target_id,
            KnowledgeRelation.relation_type == relation_type,
        )
    )
    if existing:
        return existing
    relation = KnowledgeRelation(
        source_item_id=source_id,
        target_item_id=target_id,
        relation_type=relation_type,
    )
    db.add(relation)
    return relation


def _record_resolution(
    db: Session,
    data: DuplicateResolutionRequest,
    details: dict[str, object],
) -> DuplicateResolution:
    existing = db.scalar(
        select(DuplicateResolution).where(
            or_(
                (
                    DuplicateResolution.primary_item_id == data.primary_item_id
                )
                & (
                    DuplicateResolution.secondary_item_id
                    == data.secondary_item_id
                ),
                (
                    DuplicateResolution.primary_item_id
                    == data.secondary_item_id
                )
                & (
                    DuplicateResolution.secondary_item_id == data.primary_item_id
                ),
            )
        )
    )
    if existing:
        raise QualityError("Este par ya fue resuelto.")
    result = DuplicateResolution(
        primary_item_id=data.primary_item_id,
        secondary_item_id=data.secondary_item_id,
        action=data.action,
        details=details,
    )
    db.add(result)
    return result


def resolve_duplicate(
    db: Session, data: DuplicateResolutionRequest
) -> DuplicateResolution:
    if data.primary_item_id == data.secondary_item_id:
        raise QualityError("Elegí dos conocimientos distintos.")
    primary = db.get(KnowledgeItem, data.primary_item_id)
    secondary = db.get(KnowledgeItem, data.secondary_item_id)
    if not primary or not secondary:
        raise QualityError("Uno de los conocimientos ya no existe.")
    details: dict[str, object] = {
        "primary_title": primary.title,
        "secondary_title": secondary.title,
    }
    resolution = _record_resolution(db, data, details)
    if data.action == DuplicateAction.merged:
        aliases = [secondary.canonical_answer] + [
            alias.alias for alias in secondary.aliases
        ]
        existing_aliases = {
            normalize_answer(primary.canonical_answer),
            *(alias.normalized_alias for alias in primary.aliases),
        }
        for alias_value in aliases:
            normalized = normalize_answer(alias_value)
            if normalized and normalized not in existing_aliases:
                db.add(
                    AnswerAlias(
                        knowledge_item_id=primary.id,
                        alias=alias_value,
                        normalized_alias=normalized,
                        is_preferred=False,
                    )
                )
                existing_aliases.add(normalized)
        source_keys = {
            (source.provider.casefold(), source.url) for source in primary.sources
        }
        for source in secondary.sources:
            key = (source.provider.casefold(), source.url)
            if key not in source_keys:
                db.add(
                    SourceReference(
                        knowledge_item_id=primary.id,
                        provider=source.provider,
                        url=source.url,
                        title=source.title,
                        external_id=source.external_id,
                        license=source.license,
                        language=source.language,
                        verification_notes=source.verification_notes,
                        is_primary=False,
                        content_hash=source.content_hash,
                    )
                )
                source_keys.add(key)
        relations = list(
            db.scalars(
                select(KnowledgeRelation).where(
                    or_(
                        KnowledgeRelation.source_item_id == secondary.id,
                        KnowledgeRelation.target_item_id == secondary.id,
                    )
                )
            ).all()
        )
        for relation in relations:
            source_id = (
                primary.id
                if relation.source_item_id == secondary.id
                else relation.source_item_id
            )
            target_id = (
                primary.id
                if relation.target_item_id == secondary.id
                else relation.target_item_id
            )
            if source_id != target_id:
                _relation(db, source_id, target_id, relation.relation_type)
            db.delete(relation)
        for card in db.scalars(
            select(Card).where(Card.knowledge_item_id == secondary.id)
        ).all():
            card.knowledge_item_id = primary.id
            card.active = False
        db.execute(
            update(GameAttempt)
            .where(GameAttempt.knowledge_item_id == secondary.id)
            .values(knowledge_item_id=primary.id)
        )
        db.execute(
            update(GeneratedCandidate)
            .where(GeneratedCandidate.promoted_item_id == secondary.id)
            .values(promoted_item_id=primary.id)
        )
        secondary.status = ItemStatus.archived
    elif data.action == DuplicateAction.discarded:
        secondary.status = ItemStatus.archived
        for card in secondary.cards:
            card.active = False
    elif data.action == DuplicateAction.contrast:
        _relation(db, primary.id, secondary.id, "confusable_with")
        _relation(db, secondary.id, primary.id, "confusable_with")
        card = generate_card(
            db,
            primary,
            front=f"Contrastá {primary.title} con {secondary.title}.",
            back=(
                f"{primary.title}: {primary.canonical_answer}. "
                f"{secondary.title}: {secondary.canonical_answer}."
            ),
        )
        card.card_type = CardType.contrast
    db.commit()
    db.refresh(resolution)
    return resolution


def create_relation(
    db: Session, source_id: str, target_id: str, relation_type: str
) -> KnowledgeRelation:
    if source_id == target_id:
        raise QualityError("Una relación necesita dos conocimientos distintos.")
    if not db.get(KnowledgeItem, source_id) or not db.get(
        KnowledgeItem, target_id
    ):
        raise QualityError("Uno de los conocimientos no existe.")
    relation = _relation(db, source_id, target_id, relation_type)
    db.commit()
    db.refresh(relation)
    return relation


def list_relations(db: Session, item_id: str) -> list[RelationRead]:
    rows = db.scalars(
        select(KnowledgeRelation).where(
            or_(
                KnowledgeRelation.source_item_id == item_id,
                KnowledgeRelation.target_item_id == item_id,
            )
        )
    ).all()
    result: list[RelationRead] = []
    for relation in rows:
        source = db.get(KnowledgeItem, relation.source_item_id)
        target = db.get(KnowledgeItem, relation.target_item_id)
        if source and target:
            result.append(
                RelationRead(
                    id=relation.id,
                    source_item_id=source.id,
                    source_title=source.title,
                    target_item_id=target.id,
                    target_title=target.title,
                    relation_type=relation.relation_type,
                )
            )
    return result


def review_history(
    db: Session, item_id: str, limit: int = 100
) -> list[ReviewHistoryEntry]:
    logs = db.scalars(
        select(ReviewLog)
        .join(Card)
        .where(Card.knowledge_item_id == item_id)
        .order_by(ReviewLog.reviewed_at.desc())
        .limit(limit)
    ).all()
    return [
        ReviewHistoryEntry(
            id=log.id,
            card_id=log.card_id,
            reviewed_at=log.reviewed_at,
            rating=log.rating.value,
            classification=log.classification.value,
            was_correct=log.was_correct,
            was_partial=log.was_partial,
            was_doubtful=log.was_doubtful,
            was_late_recall=log.was_late_recall,
            response_time_ms=log.response_time_ms,
            user_answer=log.user_answer,
        )
        for log in logs
    ]


def adaptive_item_scores(db: Session) -> dict[str, float]:
    scores: dict[str, float] = defaultdict(float)
    recent = datetime.now(UTC) - timedelta(days=120)
    logs = db.execute(
        select(ReviewLog, Card.knowledge_item_id)
        .join(Card, Card.id == ReviewLog.card_id)
        .where(ReviewLog.reviewed_at >= recent)
    ).all()
    for log, item_id in logs:
        if not log.was_correct:
            scores[item_id] += 4
        elif log.was_partial:
            scores[item_id] += 2.5
        elif log.was_doubtful or log.was_late_recall:
            scores[item_id] += 1.5
        else:
            scores[item_id] -= 1
    weights = {
        CognitiveOutcome.confusion: 5,
        CognitiveOutcome.total_unknown: 4,
        CognitiveOutcome.recognition_without_recall: 3.5,
        CognitiveOutcome.late_recall: 2,
        CognitiveOutcome.fragile: 1.5,
        CognitiveOutcome.secure: -1,
    }
    attempts = db.scalars(
        select(GameAttempt).where(GameAttempt.created_at >= recent)
    ).all()
    for attempt in attempts:
        if attempt.knowledge_item_id:
            scores[attempt.knowledge_item_id] += weights.get(
                attempt.cognitive_outcome, 0
            )
    overdue_before = datetime.now(UTC) - timedelta(days=2)
    overdue = db.execute(
        select(Card.knowledge_item_id, Card.due_at).where(
            Card.active.is_(True), Card.due_at < overdue_before
        )
    ).all()
    for item_id, due_at in overdue:
        overdue_days = max(
            1, (datetime.now(UTC) - _aware(due_at)).days
        )
        scores[item_id] += min(6, 1 + overdue_days / 7)
    return dict(scores)


def _safe_rate(correct: int, attempts: int) -> float:
    return round(correct / attempts * 100, 1) if attempts else 0


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def quality_overview(db: Session) -> QualityOverview:
    now = datetime.now(UTC)
    since = now - timedelta(days=90)
    logs = list(
        db.scalars(
            select(ReviewLog)
            .where(ReviewLog.reviewed_at >= since)
            .order_by(ReviewLog.reviewed_at)
        ).all()
    )
    cards = {
        card.id: card
        for card in db.scalars(select(Card).options(selectinload(Card.item))).all()
    }
    item_stats: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    category_stats: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    difficulty_stats: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
    weekly_stats: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for log in logs:
        card = cards.get(log.card_id)
        if not card:
            continue
        secure = log.was_correct and not (
            log.was_doubtful or log.was_late_recall
        )
        for stats in (
            item_stats[card.knowledge_item_id],
            category_stats[card.item.category],
            difficulty_stats[card.item.difficulty],
            weekly_stats[
                (
                    log.reviewed_at.date()
                    - timedelta(days=log.reviewed_at.weekday())
                ).isoformat()
            ],
        ):
            stats[0] += 1
            stats[1] += int(log.was_correct)
            stats[2] += int(secure)
    attempts = list(
        db.scalars(
            select(GameAttempt).where(GameAttempt.created_at >= since)
        ).all()
    )
    outcome_stats: dict[str, dict[CognitiveOutcome, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    for attempt in attempts:
        if not attempt.knowledge_item_id:
            continue
        item = db.get(KnowledgeItem, attempt.knowledge_item_id)
        if not item:
            continue
        correct = attempt.cognitive_outcome in {
            CognitiveOutcome.secure,
            CognitiveOutcome.fragile,
            CognitiveOutcome.late_recall,
        }
        secure = attempt.cognitive_outcome == CognitiveOutcome.secure
        outcome_stats[item.id][attempt.cognitive_outcome] += 1
        for stats in (
            item_stats[item.id],
            category_stats[item.category],
            difficulty_stats[item.difficulty],
            weekly_stats[
                (
                    attempt.created_at.date()
                    - timedelta(days=attempt.created_at.weekday())
                ).isoformat()
            ],
        ):
            stats[0] += 1
            stats[1] += int(correct)
            stats[2] += int(secure)
    weak_categories = [
        WeakCategory(
            category=category,
            attempts=stats[0],
            accuracy=_safe_rate(stats[1], stats[0]),
            secure_rate=_safe_rate(stats[2], stats[0]),
            priority=min(100, round(100 - _safe_rate(stats[2], stats[0]))),
        )
        for category, stats in category_stats.items()
        if stats[0] >= 2 and _safe_rate(stats[2], stats[0]) < 75
    ]
    weak_categories.sort(key=lambda value: value.priority, reverse=True)
    difficulty_performance = [
        DifficultyPerformance(
            difficulty=difficulty,
            attempts=stats[0],
            accuracy=_safe_rate(stats[1], stats[0]),
            secure_rate=_safe_rate(stats[2], stats[0]),
        )
        for difficulty, stats in sorted(difficulty_stats.items())
    ]
    weekly_performance = [
        WeeklyPerformance(
            week=week,
            attempts=stats[0],
            accuracy=_safe_rate(stats[1], stats[0]),
            secure_rate=_safe_rate(stats[2], stats[0]),
        )
        for week, stats in sorted(weekly_stats.items())[-8:]
    ]
    stale_items = list(
        db.scalars(
            select(KnowledgeItem).where(
                KnowledgeItem.status == ItemStatus.verified,
                KnowledgeItem.volatile.is_(True),
                or_(
                    KnowledgeItem.valid_as_of.is_(None),
                    KnowledgeItem.valid_as_of < stale_cutoff(db),
                ),
            )
        ).all()
    )
    active_cards = list(
        db.scalars(select(Card).where(Card.active.is_(True))).all()
    )
    retention_values = [
        FSRSReviewScheduler().retrievability(
            card.fsrs_state, desired_retention=0.9
        )
        for card in active_cards
        if card.last_reviewed_at is not None
    ]
    recommendations: list[QualityRecommendation] = []
    for category in weak_categories[:5]:
        recommendations.append(
            QualityRecommendation(
                kind="category",
                title=category.category.replace("_", " "),
                reason=(
                    f"Solo {category.secure_rate}% de recuperación segura "
                    f"en {category.attempts} intentos."
                ),
                category=category.category,
                priority=category.priority,
            )
        )
    overdue = [
        card
        for card in active_cards
        if _aware(card.due_at) < now - timedelta(days=7)
    ]
    for card in overdue[:5]:
        recommendations.append(
            QualityRecommendation(
                kind="overdue",
                title=card.item.title,
                reason="Tarjeta vencida hace más de siete días.",
                item_id=card.item.id,
                category=card.item.category,
                priority=90,
            )
        )
    for item in stale_items[:5]:
        recommendations.append(
            QualityRecommendation(
                kind="volatile",
                title=item.title,
                reason="Contenido cambiante vencido; revalidalo antes de estudiar.",
                item_id=item.id,
                category=item.category,
                priority=100,
            )
        )
    for item_id, stats in item_stats.items():
        if stats[0] >= 3 and _safe_rate(stats[1], stats[0]) < 50:
            item = db.get(KnowledgeItem, item_id)
            if item:
                recommendations.append(
                    QualityRecommendation(
                        kind="reformulate",
                        title=item.title,
                        reason="Errores repetidos: conviene reformular pregunta o aliases.",
                        item_id=item.id,
                        category=item.category,
                        priority=85,
                    )
                )
    for item_id, outcomes in outcome_stats.items():
        item = db.get(KnowledgeItem, item_id)
        if not item:
            continue
        if outcomes[CognitiveOutcome.confusion]:
            recommendations.append(
                QualityRecommendation(
                    kind="confusion",
                    title=item.title,
                    reason=(
                        "Se registró confusión: vinculalo con el concepto "
                        "confundible y creá un contraste."
                    ),
                    item_id=item.id,
                    category=item.category,
                    priority=95,
                )
            )
        elif outcomes[CognitiveOutcome.recognition_without_recall]:
            recommendations.append(
                QualityRecommendation(
                    kind="reformulate",
                    title=item.title,
                    reason=(
                        "Reconocés la explicación pero no recuperás el nombre; "
                        "conviene una tarjeta inversa."
                    ),
                    item_id=item.id,
                    category=item.category,
                    priority=88,
                )
            )
    mastered_words = sum(
        item.kind == ItemKind.vocabulary
        and stats[0] >= 3
        and _safe_rate(stats[1], stats[0]) >= 85
        for item_id, stats in item_stats.items()
        if (item := db.get(KnowledgeItem, item_id)) is not None
    )
    forgotten_items = sum(
        stats[0] >= 2 and _safe_rate(stats[1], stats[0]) < 60
        for stats in item_stats.values()
    )
    relation_count = len(
        list(db.scalars(select(KnowledgeRelation.id)).all())
    )
    duplicates = duplicate_pairs(db)
    recommendations.sort(key=lambda value: value.priority, reverse=True)
    return QualityOverview(
        estimated_retention=round(
            sum(retention_values) / len(retention_values) * 100, 1
        )
        if retention_values
        else 0,
        mastered_words=mastered_words,
        forgotten_items=forgotten_items,
        stale_volatile=[quality_item(item) for item in stale_items],
        weak_categories=weak_categories,
        difficulty_performance=difficulty_performance,
        weekly_performance=weekly_performance,
        recommendations=recommendations[:15],
        relation_count=relation_count,
        duplicate_count=len(duplicates),
    )
