from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from backend.app.api.dependencies import DBSession
from backend.app.competitive_schemas import (
    CompetitiveAnalytics,
    CompetitiveAnswer,
    CompetitiveAnswerResult,
    CompetitiveCreate,
    CompetitivePass,
    CompetitiveReport,
    CompetitiveState,
)
from backend.app.models import CompetitiveMode, SessionStatus, StudySession
from backend.app.services.competitive import (
    CompetitiveError,
    answer_current,
    competitive_analytics,
    create_competitive_session,
    finish_session,
    get_session,
    pass_current,
    pause_session,
    resume_session,
    session_report,
    session_state,
)

router = APIRouter(prefix="/competitive", tags=["competitive"])


def _http_error(exc: CompetitiveError) -> HTTPException:
    return HTTPException(status_code=409, detail=str(exc))


@router.post("/sessions", response_model=CompetitiveState, status_code=201)
def create_session(data: CompetitiveCreate, db: DBSession) -> CompetitiveState:
    try:
        return session_state(db, create_competitive_session(db, data))
    except CompetitiveError as exc:
        raise _http_error(exc) from exc


@router.get("/sessions", response_model=list[CompetitiveState])
def list_sessions(
    db: DBSession,
    mode: CompetitiveMode | None = None,
    session_status: Annotated[
        SessionStatus | None, Query(alias="status")
    ] = None,
    limit: int = Query(default=10, ge=1, le=50),
) -> list[CompetitiveState]:
    query = select(StudySession).where(
        StudySession.session_type.in_([item.value for item in CompetitiveMode])
    )
    if mode:
        query = query.where(StudySession.session_type == mode.value)
    if session_status:
        query = query.where(StudySession.status == session_status)
    sessions = db.scalars(
        query.order_by(StudySession.updated_at.desc()).limit(limit)
    ).all()
    return [session_state(db, session) for session in sessions]


@router.get("/analytics", response_model=CompetitiveAnalytics)
def analytics(db: DBSession) -> CompetitiveAnalytics:
    return competitive_analytics(db)


@router.get("/sessions/{session_id}", response_model=CompetitiveState)
def read_session(session_id: str, db: DBSession) -> CompetitiveState:
    try:
        return session_state(db, get_session(db, session_id))
    except CompetitiveError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/sessions/{session_id}/answer",
    response_model=CompetitiveAnswerResult,
)
def answer_session(
    session_id: str, data: CompetitiveAnswer, db: DBSession
) -> CompetitiveAnswerResult:
    try:
        return answer_current(db, get_session(db, session_id), data)
    except CompetitiveError as exc:
        raise _http_error(exc) from exc


@router.post("/sessions/{session_id}/pass", response_model=CompetitiveState)
def pass_session(
    session_id: str, data: CompetitivePass, db: DBSession
) -> CompetitiveState:
    try:
        return pass_current(
            db, get_session(db, session_id), data.response_time_ms
        )
    except CompetitiveError as exc:
        raise _http_error(exc) from exc


@router.post("/sessions/{session_id}/pause", response_model=CompetitiveState)
def pause(session_id: str, db: DBSession) -> CompetitiveState:
    try:
        return pause_session(db, get_session(db, session_id))
    except CompetitiveError as exc:
        raise _http_error(exc) from exc


@router.post("/sessions/{session_id}/resume", response_model=CompetitiveState)
def resume(session_id: str, db: DBSession) -> CompetitiveState:
    try:
        return resume_session(db, get_session(db, session_id))
    except CompetitiveError as exc:
        raise _http_error(exc) from exc


@router.post("/sessions/{session_id}/finish", response_model=CompetitiveState)
def finish(session_id: str, db: DBSession) -> CompetitiveState:
    try:
        return finish_session(db, get_session(db, session_id))
    except CompetitiveError as exc:
        raise _http_error(exc) from exc


@router.get("/sessions/{session_id}/report", response_model=CompetitiveReport)
def report(session_id: str, db: DBSession) -> CompetitiveReport:
    try:
        return session_report(db, get_session(db, session_id))
    except CompetitiveError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
