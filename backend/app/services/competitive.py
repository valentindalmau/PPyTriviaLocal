from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.base import ExecutableOption

from backend.app.competitive_schemas import (
    CategoryReport,
    ChallengeDefinition,
    CompetitiveAnalytics,
    CompetitiveAnswer,
    CompetitiveAnswerResult,
    CompetitiveCreate,
    CompetitiveReport,
    CompetitiveState,
    QuestionView,
    ResultSource,
)
from backend.app.models import (
    AppSetting,
    Card,
    CognitiveOutcome,
    CompetitiveMode,
    EvaluationClassification,
    GameAttempt,
    ItemStatus,
    KnowledgeItem,
    ReviewLog,
    ReviewRating,
    SessionStatus,
    StudySession,
)
from backend.app.services.evaluator import RuleBasedAnswerEvaluator
from backend.app.services.normalization import normalize_answer
from backend.app.services.quality import adaptive_item_scores, stale_cutoff
from backend.app.services.scheduler import FSRSReviewScheduler
from backend.app.settings import get_settings


class CompetitiveError(RuntimeError):
    pass


class CompetitiveSeed(BaseModel):
    challenges: list[ChallengeDefinition]


@lru_cache(maxsize=1)
def load_challenges() -> dict[str, ChallengeDefinition]:
    raw = json.loads(get_settings().competitive_seed_file.read_text(encoding="utf-8"))
    seed = CompetitiveSeed.model_validate(raw)
    return {challenge.key: challenge for challenge in seed.challenges}


def _item_options() -> tuple[ExecutableOption, ...]:
    return (
        selectinload(KnowledgeItem.aliases),
        selectinload(KnowledgeItem.sources),
        selectinload(KnowledgeItem.cards),
        selectinload(KnowledgeItem.vocabulary),
    )


def _select_items(db: Session, data: CompetitiveCreate) -> list[KnowledgeItem]:
    query = select(KnowledgeItem).where(
        KnowledgeItem.status == ItemStatus.verified,
        or_(
            KnowledgeItem.volatile.is_(False),
            KnowledgeItem.valid_as_of >= stale_cutoff(db),
        ),
    )
    if data.categories:
        query = query.where(KnowledgeItem.category.in_(data.categories))
    query = query.where(
        KnowledgeItem.difficulty >= data.difficulty_min,
        KnowledgeItem.difficulty <= data.difficulty_max,
    )
    if data.include_new and not data.include_reviewed:
        query = query.where(
            KnowledgeItem.cards.any(Card.last_reviewed_at.is_(None))
        )
    elif data.include_reviewed and not data.include_new:
        query = query.where(
            KnowledgeItem.cards.any(Card.last_reviewed_at.is_not(None))
        )
    elif not data.include_new and not data.include_reviewed:
        return []
    items = list(db.scalars(query.options(*_item_options())).all())
    priorities = adaptive_item_scores(db)
    return sorted(
        items,
        key=lambda item: (
            priorities.get(item.id, 0),
            item.updated_at,
        ),
        reverse=True,
    )


def _rosco_normalize(value: str) -> str:
    protected = value.casefold().replace("ñ", "ntildeplaceholder")
    normalized = normalize_answer(protected, remove_accents=True)
    return normalized.replace("ntildeplaceholder", "ñ")


def _rosco_items(
    candidates: list[KnowledgeItem], letters: list[str], count: int
) -> tuple[list[str], dict[str, dict[str, str]]]:
    requested = [
        _rosco_normalize(letter)[:1].upper()
        for letter in letters
        if _rosco_normalize(letter)
    ]
    if not requested:
        requested = list("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ")
    selected: list[str] = []
    metadata: dict[str, dict[str, str]] = {}
    used: set[str] = set()
    for letter in requested:
        normalized_letter = _rosco_normalize(letter)
        direct = [
            item
            for item in candidates
            if item.id not in used
            and (
                (
                    item.vocabulary is not None
                    and item.vocabulary.starts_with_letter is not None
                    and _rosco_normalize(item.vocabulary.starts_with_letter)
                    == normalized_letter
                )
                or (
                    item.vocabulary is None
                    and _rosco_normalize(item.canonical_answer).startswith(
                        normalized_letter
                    )
                )
            )
        ]
        contains = [
            item
            for item in candidates
            if item.id not in used
            and (
                (
                    item.vocabulary is not None
                    and item.vocabulary.contains_letter is not None
                    and _rosco_normalize(item.vocabulary.contains_letter)
                    == normalized_letter
                )
                or (
                    item.vocabulary is None
                    and normalized_letter in _rosco_normalize(item.canonical_answer)
                )
            )
        ]
        direct.sort(key=lambda item: item.vocabulary is None)
        contains.sort(key=lambda item: item.vocabulary is None)
        choice = direct[0] if direct else contains[0] if contains else None
        if choice is None:
            continue
        used.add(choice.id)
        selected.append(choice.id)
        metadata[choice.id] = {
            "letter": letter,
            "rule": "starts_with" if direct else "contains",
        }
        if len(selected) >= count:
            break
    return selected, metadata


def create_competitive_session(
    db: Session, data: CompetitiveCreate
) -> StudySession:
    configuration = data.model_dump(mode="json")
    challenge_modes = {
        CompetitiveMode.chronology,
        CompetitiveMode.association,
        CompetitiveMode.contrast,
    }
    if data.mode in challenge_modes:
        available = [
            f"challenge:{challenge.key}"
            for challenge in load_challenges().values()
            if challenge.mode == data.mode
            and (not data.categories or challenge.category in data.categories)
            and data.difficulty_min <= challenge.difficulty <= data.difficulty_max
        ]
        previous = db.scalar(
            select(func.count(StudySession.id)).where(
                StudySession.session_type == data.mode.value
            )
        ) or 0
        if available:
            offset = (previous * data.count) % len(available)
            rotated = available[offset:] + available[:offset]
            item_order = rotated[: data.count]
        else:
            item_order = []
    else:
        candidates = _select_items(db, data)
        if data.mode == CompetitiveMode.rosco:
            item_order, rosco_meta = _rosco_items(candidates, data.letters, data.count)
            configuration["rosco_meta"] = rosco_meta
        else:
            item_order = [item.id for item in candidates[: data.count]]
    if not item_order:
        raise CompetitiveError("No hay contenido verificado para esos filtros.")
    session = StudySession(
        session_type=data.mode.value,
        status=SessionStatus.active,
        configuration=configuration,
        item_order=item_order,
        categories=data.categories,
        difficulty=(
            data.difficulty_min
            if data.difficulty_min == data.difficulty_max
            else None
        ),
        time_limit_ms=data.timed_seconds * 1000 if data.timed_seconds else None,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_session(db: Session, session_id: str) -> StudySession:
    session = db.get(StudySession, session_id)
    if session is None or session.session_type not in {
        mode.value for mode in CompetitiveMode
    }:
        raise CompetitiveError("Sesión competitiva no encontrada.")
    return session


def _challenge_question(
    challenge: ChallengeDefinition, session: StudySession
) -> QuestionView:
    return QuestionView(
        kind="challenge",
        key=challenge.key,
        prompt=challenge.prompt,
        title=challenge.title,
        category=challenge.category,
        difficulty=challenge.difficulty,
        position=session.current_index + 1,
        total=len(session.item_order),
        round_number=session.round_number,
        payload=challenge.payload,
    )


def current_question(db: Session, session: StudySession) -> QuestionView | None:
    if session.status in {SessionStatus.completed, SessionStatus.expired}:
        return None
    if session.current_index >= len(session.item_order):
        return None
    key = session.item_order[session.current_index]
    if key.startswith("challenge:"):
        challenge = load_challenges().get(key.removeprefix("challenge:"))
        if challenge is None:
            raise CompetitiveError("El reto competitivo ya no está disponible.")
        return _challenge_question(challenge, session)
    item = db.scalar(
        select(KnowledgeItem).where(KnowledgeItem.id == key).options(*_item_options())
    )
    if item is None:
        raise CompetitiveError("El conocimiento de la sesión ya no existe.")
    letter: str | None = None
    rule: Literal["starts_with", "contains"] | None = None
    if session.session_type == CompetitiveMode.rosco.value:
        raw_meta = session.configuration.get("rosco_meta", {})
        if isinstance(raw_meta, dict):
            meta = raw_meta.get(item.id, {})
            if isinstance(meta, dict):
                letter_value = meta.get("letter")
                rule_value = meta.get("rule")
                letter = str(letter_value) if letter_value else None
                if rule_value == "starts_with":
                    rule = "starts_with"
                elif rule_value == "contains":
                    rule = "contains"
    return QuestionView(
        kind="knowledge",
        key=item.id,
        prompt=item.prompt,
        title=item.title,
        category=item.category,
        difficulty=item.difficulty,
        position=session.current_index + 1,
        total=len(session.item_order),
        round_number=session.round_number,
        letter=letter,
        letter_rule=rule,
    )


def session_state(db: Session, session: StudySession) -> CompetitiveState:
    remaining = (
        max(0, session.time_limit_ms - session.elapsed_ms)
        if session.time_limit_ms is not None
        else None
    )
    if (
        remaining == 0
        and session.status == SessionStatus.active
        and session.time_limit_ms is not None
    ):
        session.status = SessionStatus.expired
        session.finished_at = datetime.now(UTC)
        session.duration_ms = session.elapsed_ms
        db.commit()
    return CompetitiveState(
        id=session.id,
        mode=CompetitiveMode(session.session_type),
        status=session.status,
        started_at=session.started_at,
        updated_at=session.updated_at,
        finished_at=session.finished_at,
        current_index=session.current_index,
        round_number=session.round_number,
        total=len(session.item_order),
        passed=len(session.pass_queue),
        elapsed_ms=session.elapsed_ms,
        remaining_ms=remaining,
        score=session.score,
        correct_count=session.correct_count,
        incorrect_count=session.incorrect_count,
        partial_count=session.partial_count,
        secure_count=session.secure_count,
        fragile_count=session.fragile_count,
        unknown_count=session.unknown_count,
        question=current_question(db, session),
    )


def _cognitive_outcome(
    classification: EvaluationClassification,
    *,
    confidence: int | None,
    doubtful: bool,
    recognition_only: bool,
    response_time_ms: int,
) -> CognitiveOutcome:
    if classification == EvaluationClassification.correct:
        if response_time_ms > 15_000:
            return CognitiveOutcome.late_recall
        if doubtful or (confidence is not None and confidence <= 3):
            return CognitiveOutcome.fragile
        return CognitiveOutcome.secure
    if classification == EvaluationClassification.correct_fragile:
        return CognitiveOutcome.fragile
    if classification == EvaluationClassification.partial:
        return (
            CognitiveOutcome.recognition_without_recall
            if recognition_only
            else CognitiveOutcome.confusion
        )
    if confidence is not None and confidence >= 3:
        return CognitiveOutcome.confusion
    return CognitiveOutcome.total_unknown


def _score_delta(
    classification: EvaluationClassification,
    outcome: CognitiveOutcome,
    response_time_ms: int,
) -> int:
    if classification == EvaluationClassification.correct:
        base = 100
    elif classification == EvaluationClassification.correct_fragile:
        base = 70
    elif classification == EvaluationClassification.partial:
        base = 35
    else:
        return 0
    time_bonus = max(0, 40 - response_time_ms // 500)
    fragility_penalty = 20 if outcome != CognitiveOutcome.secure else 0
    return max(0, base + time_bonus - fragility_penalty)


def _apply_memory_review(
    db: Session,
    session: StudySession,
    item: KnowledgeItem,
    data: CompetitiveAnswer,
    classification: EvaluationClassification,
    outcome: CognitiveOutcome,
    normalized_answer: str,
) -> None:
    card = next((candidate for candidate in item.cards if candidate.active), None)
    if card is None:
        return
    if classification in {
        EvaluationClassification.incorrect,
        EvaluationClassification.skipped,
    }:
        rating = ReviewRating.again
    elif classification in {
        EvaluationClassification.partial,
        EvaluationClassification.correct_fragile,
    } or outcome != CognitiveOutcome.secure:
        rating = ReviewRating.hard
    else:
        rating = ReviewRating.good
    now = datetime.now(UTC)
    retention_setting = db.get(AppSetting, "study")
    desired_retention = (
        float(retention_setting.value.get("desired_retention", 0.9))
        if retention_setting
        else 0.9
    )
    result = FSRSReviewScheduler().review(
        card.fsrs_state,
        rating,
        desired_retention=desired_retention,
        review_time=now,
    )
    answer_text = (
        data.answer
        if isinstance(data.answer, str)
        else json.dumps(data.answer, ensure_ascii=False)
    )
    db.add(
        ReviewLog(
            card_id=card.id,
            reviewed_at=now,
            rating=rating,
            was_correct=classification
            in {
                EvaluationClassification.correct,
                EvaluationClassification.correct_fragile,
            },
            was_partial=classification == EvaluationClassification.partial,
            was_doubtful=data.doubtful
            or outcome in {CognitiveOutcome.fragile, CognitiveOutcome.late_recall},
            was_late_recall=outcome == CognitiveOutcome.late_recall,
            response_time_ms=data.response_time_ms,
            user_answer=answer_text,
            normalized_user_answer=normalized_answer,
            classification=classification,
            evaluation_method=f"competitive:{session.session_type}",
            session_id=session.id,
            fsrs_log=result.review_log_json,
        )
    )
    card.fsrs_state = result.state_json
    card.due_at = result.due_at
    card.last_reviewed_at = now


def _advance(session: StudySession) -> None:
    session.current_index += 1
    if session.current_index < len(session.item_order):
        return
    if (
        session.session_type == CompetitiveMode.rosco.value
        and session.round_number == 1
        and session.pass_queue
    ):
        session.item_order = list(session.pass_queue)
        session.pass_queue = []
        session.current_index = 0
        session.round_number = 2
        return
    session.status = SessionStatus.completed
    session.finished_at = datetime.now(UTC)
    session.duration_ms = session.elapsed_ms


def _update_session_counts(
    session: StudySession,
    classification: EvaluationClassification,
    outcome: CognitiveOutcome,
    score_delta: int,
) -> None:
    session.question_count += 1
    session.score += score_delta
    if classification in {
        EvaluationClassification.correct,
        EvaluationClassification.correct_fragile,
    }:
        session.correct_count += 1
    elif classification == EvaluationClassification.partial:
        session.partial_count += 1
    else:
        session.incorrect_count += 1
    if outcome == CognitiveOutcome.secure:
        session.secure_count += 1
    elif outcome in {
        CognitiveOutcome.fragile,
        CognitiveOutcome.late_recall,
        CognitiveOutcome.recognition_without_recall,
    }:
        session.fragile_count += 1
    else:
        session.unknown_count += 1


def _score_challenge(
    challenge: ChallengeDefinition,
    answer: str | list[str] | dict[str, str],
) -> tuple[EvaluationClassification, str]:
    solution = challenge.solution
    if isinstance(solution, list) and isinstance(answer, list):
        correct_parts = sum(
            left == right for left, right in zip(solution, answer, strict=False)
        )
        if answer == solution:
            return EvaluationClassification.correct, "Orden completamente correcto."
        if correct_parts:
            return (
                EvaluationClassification.partial,
                f"{correct_parts} posiciones estaban en el lugar correcto.",
            )
    elif isinstance(solution, dict) and isinstance(answer, dict):
        correct_parts = sum(answer.get(key) == value for key, value in solution.items())
        if answer == solution:
            return EvaluationClassification.correct, "Todas las asociaciones son correctas."
        if correct_parts:
            return (
                EvaluationClassification.partial,
                f"{correct_parts} de {len(solution)} asociaciones son correctas.",
            )
    return EvaluationClassification.incorrect, "La solución no coincide."


def answer_current(
    db: Session, session: StudySession, data: CompetitiveAnswer
) -> CompetitiveAnswerResult:
    if session.status != SessionStatus.active:
        raise CompetitiveError("La sesión no está activa.")
    question = current_question(db, session)
    if question is None:
        raise CompetitiveError("La sesión no tiene una pregunta pendiente.")
    sources: list[ResultSource] = []
    item: KnowledgeItem | None = None
    if question.kind == "challenge":
        challenge = load_challenges()[question.key]
        classification, reason = _score_challenge(challenge, data.answer)
        canonical: str | list[str] | dict[str, str] = challenge.solution
        explanation = challenge.explanation
        normalized = (
            normalize_answer(data.answer)
            if isinstance(data.answer, str)
            else json.dumps(data.answer, ensure_ascii=False, sort_keys=True)
        )
    else:
        if not isinstance(data.answer, str):
            raise CompetitiveError("Esta pregunta requiere una respuesta escrita.")
        item = db.scalar(
            select(KnowledgeItem)
            .where(KnowledgeItem.id == question.key)
            .options(*_item_options())
        )
        if item is None:
            raise CompetitiveError("El conocimiento ya no existe.")
        evaluation = RuleBasedAnswerEvaluator().evaluate(
            data.answer,
            item.canonical_answer,
            [alias.alias for alias in item.aliases],
            doubtful=data.doubtful,
        )
        classification = evaluation.classification
        reason = evaluation.reason
        canonical = item.canonical_answer
        explanation = item.explanation
        normalized = evaluation.normalized_answer
        sources = [
            ResultSource(provider=source.provider, title=source.title, url=source.url)
            for source in item.sources
        ]
    outcome = _cognitive_outcome(
        classification,
        confidence=data.confidence,
        doubtful=data.doubtful,
        recognition_only=data.recognition_only,
        response_time_ms=data.response_time_ms,
    )
    delta = _score_delta(classification, outcome, data.response_time_ms)
    answer_text = (
        data.answer
        if isinstance(data.answer, str)
        else json.dumps(data.answer, ensure_ascii=False)
    )
    db.add(
        GameAttempt(
            session_id=session.id,
            knowledge_item_id=item.id if item else None,
            challenge_key=question.key if question.kind == "challenge" else None,
            sequence=session.question_count + 1,
            round_number=session.round_number,
            prompt_snapshot=question.prompt,
            user_answer=answer_text,
            normalized_user_answer=normalized,
            classification=classification,
            cognitive_outcome=outcome,
            confidence=data.confidence,
            response_time_ms=data.response_time_ms,
            details={
                "reason": reason,
                "category": question.category,
                "title": question.title,
                "recognition_only": data.recognition_only,
            },
        )
    )
    if item:
        _apply_memory_review(
            db, session, item, data, classification, outcome, normalized
        )
    session.elapsed_ms += data.response_time_ms
    _update_session_counts(session, classification, outcome, delta)
    _advance(session)
    if (
        session.time_limit_ms is not None
        and session.elapsed_ms >= session.time_limit_ms
        and session.finished_at is None
    ):
        session.status = SessionStatus.expired
        session.finished_at = datetime.now(UTC)
        session.duration_ms = session.elapsed_ms
    db.commit()
    db.refresh(session)
    return CompetitiveAnswerResult(
        classification=classification,
        cognitive_outcome=outcome,
        correct=classification
        in {
            EvaluationClassification.correct,
            EvaluationClassification.correct_fragile,
        },
        reason=reason,
        canonical_answer=canonical,
        explanation=explanation,
        sources=sources,
        score_delta=delta,
        next_state=session_state(db, session),
    )


def pass_current(
    db: Session, session: StudySession, response_time_ms: int
) -> CompetitiveState:
    if session.session_type != CompetitiveMode.rosco.value:
        raise CompetitiveError("Pasapalabra solo está disponible en el rosco.")
    if session.status != SessionStatus.active:
        raise CompetitiveError("La sesión no está activa.")
    question = current_question(db, session)
    if question is None:
        raise CompetitiveError("No hay una letra pendiente.")
    session.elapsed_ms += response_time_ms
    key = session.item_order[session.current_index]
    if session.round_number == 1:
        session.pass_queue = [*session.pass_queue, key]
    else:
        db.add(
            GameAttempt(
                session_id=session.id,
                knowledge_item_id=question.key,
                sequence=session.question_count + 1,
                round_number=2,
                prompt_snapshot=question.prompt,
                classification=EvaluationClassification.skipped,
                cognitive_outcome=CognitiveOutcome.total_unknown,
                response_time_ms=response_time_ms,
                details={"category": question.category, "title": question.title},
            )
        )
        _update_session_counts(
            session,
            EvaluationClassification.skipped,
            CognitiveOutcome.total_unknown,
            0,
        )
    _advance(session)
    db.commit()
    db.refresh(session)
    return session_state(db, session)


def pause_session(db: Session, session: StudySession) -> CompetitiveState:
    if session.status != SessionStatus.active:
        raise CompetitiveError("Solo se puede pausar una sesión activa.")
    session.status = SessionStatus.paused
    db.commit()
    db.refresh(session)
    return session_state(db, session)


def resume_session(db: Session, session: StudySession) -> CompetitiveState:
    if session.status != SessionStatus.paused:
        raise CompetitiveError("La sesión no está pausada.")
    session.status = SessionStatus.active
    db.commit()
    db.refresh(session)
    return session_state(db, session)


def finish_session(db: Session, session: StudySession) -> CompetitiveState:
    if session.status not in {SessionStatus.completed, SessionStatus.expired}:
        session.status = SessionStatus.completed
        session.finished_at = datetime.now(UTC)
        session.duration_ms = session.elapsed_ms
        db.commit()
        db.refresh(session)
    return session_state(db, session)


def session_report(db: Session, session: StudySession) -> CompetitiveReport:
    attempts = list(
        db.scalars(
            select(GameAttempt)
            .where(GameAttempt.session_id == session.id)
            .order_by(GameAttempt.sequence)
        ).all()
    )
    outcomes = Counter(attempt.cognitive_outcome for attempt in attempts)
    categories: dict[str, list[GameAttempt]] = defaultdict(list)
    for attempt in attempts:
        category = str(attempt.details.get("category", "sin_categoria"))
        categories[category].append(attempt)
    category_reports: list[CategoryReport] = []
    for category, values in categories.items():
        correct = sum(
            attempt.classification
            in {
                EvaluationClassification.correct,
                EvaluationClassification.correct_fragile,
            }
            for attempt in values
        )
        category_reports.append(
            CategoryReport(
                category=category,
                attempts=len(values),
                secure=sum(
                    attempt.cognitive_outcome == CognitiveOutcome.secure
                    for attempt in values
                ),
                fragile=sum(
                    attempt.cognitive_outcome
                    in {
                        CognitiveOutcome.fragile,
                        CognitiveOutcome.late_recall,
                        CognitiveOutcome.recognition_without_recall,
                    }
                    for attempt in values
                ),
                unknown=sum(
                    attempt.cognitive_outcome
                    in {CognitiveOutcome.confusion, CognitiveOutcome.total_unknown}
                    for attempt in values
                ),
                accuracy=round(correct / len(values) * 100, 1),
            )
        )
    average = (
        round(sum(attempt.response_time_ms for attempt in attempts) / len(attempts))
        if attempts
        else 0
    )
    return CompetitiveReport(
        session=session_state(db, session),
        attempts=len(attempts),
        secure=outcomes[CognitiveOutcome.secure],
        fragile=outcomes[CognitiveOutcome.fragile],
        late_recall=outcomes[CognitiveOutcome.late_recall],
        confusion=outcomes[CognitiveOutcome.confusion],
        recognition_without_recall=outcomes[
            CognitiveOutcome.recognition_without_recall
        ],
        total_unknown=outcomes[CognitiveOutcome.total_unknown],
        average_response_ms=average,
        categories=sorted(
            category_reports, key=lambda report: report.accuracy
        ),
    )


def competitive_analytics(db: Session) -> CompetitiveAnalytics:
    competitive_types = [mode.value for mode in CompetitiveMode]
    sessions = list(
        db.scalars(
            select(StudySession).where(
                StudySession.session_type.in_(competitive_types)
            )
        ).all()
    )
    attempts = list(db.scalars(select(GameAttempt)).all())
    outcomes = Counter(attempt.cognitive_outcome for attempt in attempts)
    total = len(attempts)
    confusion_titles = Counter(
        str(attempt.details.get("title", attempt.prompt_snapshot))
        for attempt in attempts
        if attempt.cognitive_outcome == CognitiveOutcome.confusion
    )
    return CompetitiveAnalytics(
        total_sessions=len(sessions),
        completed_sessions=sum(
            session.status in {SessionStatus.completed, SessionStatus.expired}
            for session in sessions
        ),
        total_attempts=total,
        secure_rate=round(outcomes[CognitiveOutcome.secure] / total * 100, 1)
        if total
        else 0,
        fragile_rate=round(
            (
                outcomes[CognitiveOutcome.fragile]
                + outcomes[CognitiveOutcome.late_recall]
                + outcomes[CognitiveOutcome.recognition_without_recall]
            )
            / total
            * 100,
            1,
        )
        if total
        else 0,
        unknown_rate=round(
            (
                outcomes[CognitiveOutcome.confusion]
                + outcomes[CognitiveOutcome.total_unknown]
            )
            / total
            * 100,
            1,
        )
        if total
        else 0,
        average_response_ms=round(
            sum(attempt.response_time_ms for attempt in attempts) / total
        )
        if total
        else 0,
        frequent_confusions=[
            {"title": title, "count": count}
            for title, count in confusion_titles.most_common(5)
        ],
    )
