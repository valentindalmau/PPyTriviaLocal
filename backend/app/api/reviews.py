from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import selectinload

from backend.app.api.dependencies import DBSession
from backend.app.models import (
    AppSetting,
    Card,
    EvaluationClassification,
    ItemStatus,
    KnowledgeItem,
    ReviewLog,
    StudySession,
)
from backend.app.schemas import (
    DueCardRead,
    EvaluationRead,
    EvaluationRequest,
    RatingRequest,
    RatingResult,
    StudySessionCreate,
    StudySessionRead,
)
from backend.app.services.evaluator import RuleBasedAnswerEvaluator
from backend.app.services.quality import stale_cutoff
from backend.app.services.scheduler import FSRSReviewScheduler
from backend.app.settings import get_settings

router = APIRouter(prefix="/reviews", tags=["reviews"])


def get_card(db: DBSession, card_id: str) -> Card:
    card = db.scalar(
        select(Card)
        .where(Card.id == card_id)
        .options(
            selectinload(Card.item).selectinload(KnowledgeItem.aliases),
            selectinload(Card.item).selectinload(KnowledgeItem.sources),
            selectinload(Card.item).selectinload(KnowledgeItem.cards),
            selectinload(Card.item).selectinload(KnowledgeItem.vocabulary),
        )
    )
    if not card:
        raise HTTPException(status_code=404, detail="Tarjeta no encontrada")
    return card


def desired_retention(db: DBSession) -> float:
    setting = db.get(AppSetting, "study")
    if setting and "desired_retention" in setting.value:
        return float(setting.value["desired_retention"])
    return get_settings().desired_retention


def ignore_accents(db: DBSession) -> bool:
    setting = db.get(AppSetting, "study")
    if setting and "ignore_accents" in setting.value:
        return bool(setting.value["ignore_accents"])
    return True


@router.post("/sessions", response_model=StudySessionRead, status_code=201)
def create_study_session(
    data: StudySessionCreate, db: DBSession
) -> StudySession:
    session = StudySession(**data.model_dump())
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.post("/sessions/{session_id}/finish", response_model=StudySessionRead)
def finish_study_session(session_id: str, db: DBSession) -> StudySession:
    session = db.get(StudySession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    now = datetime.now(UTC)
    totals = db.execute(
        select(
            func.count(ReviewLog.id),
            func.sum(case((ReviewLog.was_correct.is_(True), 1), else_=0)),
            func.sum(case((ReviewLog.was_correct.is_(False), 1), else_=0)),
            func.sum(case((ReviewLog.was_partial.is_(True), 1), else_=0)),
            func.sum(ReviewLog.response_time_ms),
        ).where(ReviewLog.session_id == session.id)
    ).one()
    session.finished_at = now
    session.question_count = int(totals[0] or 0)
    session.correct_count = int(totals[1] or 0)
    session.incorrect_count = int(totals[2] or 0)
    session.partial_count = int(totals[3] or 0)
    session.duration_ms = int(totals[4] or 0)
    db.commit()
    db.refresh(session)
    return session


@router.get("/due", response_model=list[DueCardRead])
def due_cards(
    db: DBSession,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict[str, object]]:
    now = datetime.now(UTC)
    cards = db.scalars(
        select(Card)
        .join(Card.item)
        .where(
            Card.active.is_(True),
            Card.due_at <= now,
            Card.item.has(status=ItemStatus.verified),
            or_(
                KnowledgeItem.volatile.is_(False),
                KnowledgeItem.valid_as_of >= stale_cutoff(db),
            ),
        )
        .options(
            selectinload(Card.item).selectinload(KnowledgeItem.aliases),
            selectinload(Card.item).selectinload(KnowledgeItem.sources),
            selectinload(Card.item).selectinload(KnowledgeItem.cards),
            selectinload(Card.item).selectinload(KnowledgeItem.vocabulary),
        )
        .order_by(Card.due_at)
        .limit(limit)
    ).all()
    return [
        {
            "id": card.id,
            "knowledge_item_id": card.knowledge_item_id,
            "card_type": card.card_type,
            "front": card.front,
            "back": card.back,
            "active": card.active,
            "due_at": card.due_at,
            "last_reviewed_at": card.last_reviewed_at,
            "item": card.item,
        }
        for card in cards
    ]


@router.post("/{card_id}/answer", response_model=EvaluationRead)
def answer_card(card_id: str, data: EvaluationRequest, db: DBSession) -> EvaluationRead:
    card = get_card(db, card_id)
    evaluation = RuleBasedAnswerEvaluator().evaluate(
        data.answer,
        card.item.canonical_answer,
        [alias.alias for alias in card.item.aliases],
        allow_without_accents=(
            data.allow_without_accents
            if data.allow_without_accents is not None
            else ignore_accents(db)
        ),
        doubtful=data.doubtful,
    )
    return EvaluationRead(**evaluation.__dict__)


@router.post("/{card_id}/rate", response_model=RatingResult)
def rate_card(card_id: str, data: RatingRequest, db: DBSession) -> RatingResult:
    card = get_card(db, card_id)
    now = datetime.now(UTC)
    result = FSRSReviewScheduler().review(
        card.fsrs_state,
        data.rating,
        desired_retention=desired_retention(db),
        review_time=now,
    )
    normalized = RuleBasedAnswerEvaluator().evaluate(
        data.user_answer,
        card.item.canonical_answer,
        [alias.alias for alias in card.item.aliases],
    ).normalized_answer
    was_correct = data.classification in {
        EvaluationClassification.correct,
        EvaluationClassification.correct_fragile,
    }
    log = ReviewLog(
        card_id=card.id,
        reviewed_at=now,
        rating=data.rating,
        was_correct=was_correct,
        was_partial=data.classification == EvaluationClassification.partial,
        was_doubtful=data.doubtful
        or data.classification == EvaluationClassification.correct_fragile,
        was_late_recall=data.late_recall,
        response_time_ms=data.response_time_ms,
        user_answer=data.user_answer,
        normalized_user_answer=normalized,
        classification=data.classification,
        session_id=data.session_id,
        fsrs_log=result.review_log_json,
    )
    card.fsrs_state = result.state_json
    card.due_at = result.due_at
    card.last_reviewed_at = now
    db.add(log)
    db.commit()
    db.refresh(card)
    db.refresh(log)
    return RatingResult(card=card, next_due_at=card.due_at, review_log_id=log.id)
