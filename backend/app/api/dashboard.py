from datetime import UTC, datetime, time, timedelta

from fastapi import APIRouter
from sqlalchemy import case, func, or_, select

from backend.app.api.dependencies import DBSession
from backend.app.models import (
    Card,
    EvaluationClassification,
    ItemStatus,
    KnowledgeItem,
    ReviewLog,
)
from backend.app.schemas import CategoryPerformance, DashboardRead
from backend.app.services.quality import stale_cutoff

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardRead)
def dashboard(db: DBSession) -> DashboardRead:
    now = datetime.now(UTC)
    today = datetime.combine(now.date(), time.min, tzinfo=UTC)
    since = now - timedelta(days=30)
    current_content = or_(
        KnowledgeItem.volatile.is_(False),
        KnowledgeItem.valid_as_of >= stale_cutoff(db),
    )
    due_cards = (
        db.scalar(
            select(func.count(Card.id))
            .join(KnowledgeItem)
            .where(
                Card.active.is_(True),
                Card.due_at <= now,
                KnowledgeItem.status == ItemStatus.verified,
                current_content,
            )
        )
        or 0
    )
    total_items = db.scalar(select(func.count(KnowledgeItem.id))) or 0
    verified_items = (
        db.scalar(
            select(func.count(KnowledgeItem.id)).where(
                KnowledgeItem.status == ItemStatus.verified
            )
        )
        or 0
    )
    new_cards = (
        db.scalar(
            select(func.count(Card.id))
            .join(KnowledgeItem)
            .where(
                Card.active.is_(True),
                Card.last_reviewed_at.is_(None),
                KnowledgeItem.status == ItemStatus.verified,
                current_content,
            )
        )
        or 0
    )
    reviewed_today = (
        db.scalar(select(func.count(ReviewLog.id)).where(ReviewLog.reviewed_at >= today)) or 0
    )
    summary = db.execute(
        select(
            func.count(ReviewLog.id),
            func.sum(case((ReviewLog.was_correct.is_(True), 1), else_=0)),
            func.sum(
                case(
                    (
                        ReviewLog.classification == EvaluationClassification.correct,
                        1,
                    ),
                    else_=0,
                )
            ),
            func.sum(case((ReviewLog.was_partial.is_(True), 1), else_=0)),
            func.avg(ReviewLog.response_time_ms),
        ).where(ReviewLog.reviewed_at >= since)
    ).one()
    attempts = int(summary[0] or 0)
    correct = int(summary[1] or 0)
    safe = int(summary[2] or 0)

    category_rows = db.execute(
        select(
            KnowledgeItem.category,
            func.count(ReviewLog.id),
            func.sum(case((ReviewLog.was_correct.is_(True), 1), else_=0)),
        )
        .join(Card, Card.knowledge_item_id == KnowledgeItem.id)
        .join(ReviewLog, ReviewLog.card_id == Card.id)
        .where(ReviewLog.reviewed_at >= since)
        .group_by(KnowledgeItem.category)
        .order_by(func.count(ReviewLog.id).desc())
    ).all()
    categories = [
        CategoryPerformance(
            category=row[0],
            attempts=int(row[1]),
            correct=int(row[2] or 0),
            accuracy=round((int(row[2] or 0) / int(row[1])) * 100, 1),
        )
        for row in category_rows
    ]
    return DashboardRead(
        due_cards=due_cards,
        total_items=total_items,
        verified_items=verified_items,
        new_cards=new_cards,
        reviewed_today=reviewed_today,
        accuracy_30d=round((correct / attempts) * 100, 1) if attempts else 0,
        safe_accuracy_30d=round((safe / attempts) * 100, 1) if attempts else 0,
        partial_30d=int(summary[3] or 0),
        average_response_ms_30d=round(float(summary[4] or 0)),
        category_performance=categories,
    )
