from __future__ import annotations
from datetime import UTC, datetime, timedelta
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from backend.app.api.dependencies import DBSession
from backend.app.models import (
    DictionaryDataset, DictionaryDatasetStatus, DictionaryEntry, DictionaryEntryProgress,
    DictionarySense, DictionarySenseProgress, SessionStatus, StudySession, new_uuid,
)
from backend.app.services.dictionary import JsonDictionaryProvider, normalize_lemma

router = APIRouter(prefix="/dictionary", tags=["dictionary"])

class ImportRequest(BaseModel):
    provider: str = "json"
    edition: str = "23"
    release: str = "23.0-2014"
    entries: list[dict] = Field(default_factory=list)
    expected_entry_count: int = 0

class SessionRequest(BaseModel):
    dataset_id: str
    mode: str = "study"
    limit: int = Field(default=20, ge=1, le=200)

class AnswerRequest(BaseModel):
    answer: str = ""

def _sense_payload(sense: DictionarySense, lemma: str | None = None) -> dict:
    return {"id": sense.id, "entry_id": sense.entry_id, "lemma": lemma,
            "number": sense.sense_number, "definition": sense.display_definition,
            "labels": sense.usage_labels, "examples": sense.examples}

def _refresh_mastery(db, entry_id: str) -> None:
    entry = db.get(DictionaryEntry, entry_id)
    progress = db.get(DictionaryEntryProgress, entry_id)
    if not entry or not progress or progress.study_exposures < 1 or len(progress.simple_correct_days) < 2:
        return
    senses = db.scalars(select(DictionarySense).where(DictionarySense.entry_id == entry_id, DictionarySense.active.is_(True))).all()
    sense_progress = [db.get(DictionarySenseProgress, sense.id) for sense in senses]
    if senses and all(item and item.presented > 0 and item.correct > 0 and not item.pending_relearning and item.fsrs_state == "review" for item in sense_progress):
        progress.status = "dominado"

def _entry_read(e: DictionaryEntry) -> dict:
    return {"id": e.id, "lemma": e.lemma, "display_headword": e.display_headword, "homograph_number": e.homograph_number, "part_of_speech": e.part_of_speech, "etymology": e.etymology, "variants": e.variants, "senses": [{"id": s.id, "number": s.sense_number, "definition": s.definition, "display_definition": s.display_definition, "labels": s.usage_labels, "examples": s.examples} for s in e.senses]}

@router.get("/datasets")
def datasets(db: DBSession): return [{"id": d.id, "provider": d.provider, "edition": d.edition, "release": d.release, "status": d.status, "entries": d.actual_entry_count, "senses": d.actual_sense_count, "expected_entries": d.expected_entry_count} for d in db.scalars(select(DictionaryDataset).order_by(DictionaryDataset.created_at.desc())).all()]

@router.get("/imports/{dataset_id}")
def import_status(dataset_id: str, db: DBSession):
    dataset = db.get(DictionaryDataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Importación no encontrada")
    return {"id": dataset.id, "status": dataset.status, "provider": dataset.provider, "edition": dataset.edition, "release": dataset.release, "expected_entries": dataset.expected_entry_count, "entries": dataset.actual_entry_count, "senses": dataset.actual_sense_count, "metadata": dataset.source_metadata}

@router.post("/imports")
def import_json(request: ImportRequest, db: DBSession):
    dataset = DictionaryDataset(id=new_uuid(), provider=request.provider, edition=request.edition, release=request.release, expected_entry_count=request.expected_entry_count, status=DictionaryDatasetStatus.importing, license_notes="Fuente externa; no redistribuir automáticamente.")
    db.add(dataset); db.flush(); provider = JsonDictionaryProvider(request.entries); errors = []
    for order, raw in enumerate(request.entries):
        lemma = str(raw.get("lemma", raw.get("headword", ""))).strip()
        article = provider.fetch(lemma)
        if not article: errors.append(lemma); continue
        homograph = raw.get("homograph_number", article.homograph_number)
        external_id = article.external_id or f"{normalize_lemma(article.lemma)}:{homograph or order}"
        entry = DictionaryEntry(dataset_id=dataset.id, external_id=external_id, lemma=article.lemma, normalized_lemma=normalize_lemma(article.lemma), display_headword=article.display_headword, homograph_number=homograph, part_of_speech=article.part_of_speech, etymology=article.etymology, variants=article.variants or [], source_order=order)
        raw_senses = raw.get("senses") or article.senses
        entry.senses = [DictionarySense(definition=str(s.get("definition", "")), display_definition=str(s.get("display_definition", s.get("definition", ""))), sense_number=str(s.get("number", i + 1)), source_order=i, usage_labels=s.get("usage_labels", s.get("labels", [])), examples=s.get("examples", []), cross_references=s.get("cross_references", [])) for i, s in enumerate(raw_senses)]
        db.add(entry); db.flush(); db.add(DictionaryEntryProgress(entry_id=entry.id, status="estudiando")); [db.add(DictionarySenseProgress(sense_id=s.id)) for s in entry.senses]
    dataset.actual_entry_count = len(dataset.entries)
    dataset.actual_sense_count = sum(len(e.senses) for e in dataset.entries)
    dataset.source_metadata = {"errors": errors, "input_entries": len(request.entries)}
    dataset.status = DictionaryDatasetStatus.ready if not errors and dataset.actual_entry_count == request.expected_entry_count else DictionaryDatasetStatus.incomplete
    db.commit(); return {"dataset_id": dataset.id, "status": dataset.status, "entries": dataset.actual_entry_count, "senses": dataset.actual_sense_count, "errors": errors}

@router.get("/entries")
def entries(db: DBSession, dataset_id: str, q: str | None = None, limit: int = Query(50, le=200), offset: int = 0):
    stmt = select(DictionaryEntry).where(DictionaryEntry.dataset_id == dataset_id, DictionaryEntry.active.is_(True)).order_by(DictionaryEntry.source_order).limit(limit).offset(offset)
    if q: stmt = stmt.where(DictionaryEntry.normalized_lemma.contains(normalize_lemma(q)))
    rows = db.scalars(stmt).all(); return {"items": [_entry_read(e) for e in rows], "total": len(rows), "limit": limit, "offset": offset}

@router.get("/entries/{entry_id}")
def entry(entry_id: str, db: DBSession):
    obj = db.get(DictionaryEntry, entry_id)
    if not obj: raise HTTPException(404, "Artículo no encontrado")
    return _entry_read(obj)

@router.get("/stats")
def stats(db: DBSession):
    return {"datasets": db.scalar(select(func.count(DictionaryDataset.id))) or 0, "entries": db.scalar(select(func.count(DictionaryEntry.id))) or 0, "senses": db.scalar(select(func.count(DictionarySense.id))) or 0, "dominated_entries": db.scalar(select(func.count(DictionaryEntryProgress.entry_id)).where(DictionaryEntryProgress.status == "dominado")) or 0}

@router.post("/study/sessions")
def start_study(request: SessionRequest, db: DBSession):
    senses = db.scalars(select(DictionarySense).join(DictionaryEntry).where(DictionaryEntry.dataset_id == request.dataset_id, DictionarySense.active.is_(True)).order_by(DictionaryEntry.source_order, DictionarySense.source_order).limit(request.limit)).all()
    if not senses: raise HTTPException(404, "El dataset no contiene acepciones activas")
    session = StudySession(session_type="dictionary_study", status=SessionStatus.active, configuration={"dataset_id": request.dataset_id, "mode": "study"}, item_order=[s.id for s in senses])
    db.add(session)
    for sense in senses:
        progress = db.get(DictionarySenseProgress, sense.id)
        if progress is None: db.add(DictionarySenseProgress(sense_id=sense.id))
    db.commit()
    return {"id": session.id, "status": session.status, "current": _sense_payload(senses[0], senses[0].entry.lemma), "total": len(senses)}

@router.get("/study/sessions/{session_id}")
def get_dictionary_session(session_id: str, db: DBSession):
    session = db.get(StudySession, session_id)
    if not session or not session.session_type.startswith("dictionary_"): raise HTTPException(404, "Sesión no encontrada")
    sense = db.get(DictionarySense, session.item_order[session.current_index]) if session.current_index < len(session.item_order) else None
    return {"id": session.id, "status": session.status, "mode": session.configuration.get("mode"), "current": _sense_payload(sense, sense.entry.lemma) if sense else None, "current_index": session.current_index, "total": len(session.item_order), "correct": session.correct_count, "incorrect": session.incorrect_count}

@router.post("/study/sessions/{session_id}/seen")
def mark_seen(session_id: str, db: DBSession):
    session = db.get(StudySession, session_id)
    if not session: raise HTTPException(404, "Sesión no encontrada")
    if session.current_index < len(session.item_order):
        sense = db.get(DictionarySense, session.item_order[session.current_index]); progress = db.get(DictionarySenseProgress, sense.id)
        progress.presented += 1
        entry_progress = db.get(DictionaryEntryProgress, sense.entry_id) or DictionaryEntryProgress(entry_id=sense.entry_id)
        entry_progress.study_exposures += 1; entry_progress.last_studied_at = datetime.now(UTC); entry_progress.status = "en_practica"
        db.add(entry_progress); session.current_index += 1; session.question_count += 1; db.commit()
    return get_dictionary_session(session_id, db)

@router.post("/practice/sessions")
def start_practice(request: SessionRequest, db: DBSession):
    request.mode = "practice"
    return start_study(request, db)

@router.post("/practice/sessions/{session_id}/answer")
def answer_dictionary(session_id: str, request: AnswerRequest, db: DBSession):
    session = db.get(StudySession, session_id)
    if not session or not session.item_order: raise HTTPException(404, "Sesión no encontrada")
    index = min(session.current_index, len(session.item_order) - 1); sense = db.get(DictionarySense, session.item_order[index]); expected = normalize_lemma(sense.entry.lemma)
    correct = normalize_lemma(request.answer) == expected
    progress = db.get(DictionarySenseProgress, sense.id) or DictionarySenseProgress(sense_id=sense.id)
    progress.presented += 1
    if correct:
        progress.correct += 1
        progress.pending_relearning = False
        progress.fsrs_state = "review" if progress.correct > 1 else "learning"
        progress.due_at = datetime.now(UTC) + timedelta(days=1 if progress.correct == 1 else 3)
    else:
        progress.failures += 1
        progress.pending_relearning = True
        progress.fsrs_state = "relearning"
        progress.due_at = datetime.now(UTC) + timedelta(minutes=10)
    db.add(progress)
    entry_progress = db.get(DictionaryEntryProgress, sense.entry_id) or DictionaryEntryProgress(entry_id=sense.entry_id)
    if correct:
        entry_progress.simple_correct += 1
        today = datetime.now(UTC).date().isoformat()
        if today not in entry_progress.simple_correct_days:
            entry_progress.simple_correct_days = [*entry_progress.simple_correct_days, today]
        entry_progress.status = "consolidando" if entry_progress.simple_correct >= 2 else "en_practica"
    else: entry_progress.status = "reaprendiendo"
    db.add(entry_progress); session.question_count += 1
    _refresh_mastery(db, sense.entry_id)
    if correct: session.correct_count += 1
    else: session.incorrect_count += 1
    session.current_index += 1
    if session.current_index >= len(session.item_order):
        session.status = SessionStatus.completed
        session.finished_at = datetime.now(UTC)
    db.commit()
    return {"correct": correct, "expected": sense.entry.lemma, "sense": _sense_payload(sense), "session": get_dictionary_session(session_id, db)}

@router.post("/practice/sessions/{session_id}/pass")
def pass_dictionary(session_id: str, db: DBSession):
    session = db.get(StudySession, session_id)
    if not session: raise HTTPException(404, "Sesión no encontrada")
    if session.current_index < len(session.item_order): session.item_order.append(session.item_order[session.current_index]); session.current_index += 1
    db.commit(); return get_dictionary_session(session_id, db)

@router.get("/progress")
def progress(db: DBSession, dataset_id: str):
    rows = db.execute(select(DictionaryEntryProgress, DictionaryEntry).join(DictionaryEntry, DictionaryEntry.id == DictionaryEntryProgress.entry_id).where(DictionaryEntry.dataset_id == dataset_id)).all()
    sense_rows = db.execute(select(DictionarySenseProgress, DictionarySense).join(DictionarySense, DictionarySense.id == DictionarySenseProgress.sense_id).join(DictionaryEntry, DictionaryEntry.id == DictionarySense.entry_id).where(DictionaryEntry.dataset_id == dataset_id)).all()
    return {"total": len(rows), "studied": sum(p.study_exposures > 0 for p, _ in rows), "dominated": sum(p.status == "dominado" for p, _ in rows), "relearning": sum(p.status == "reaprendiendo" for p, _ in rows), "senses": {"total": len(sense_rows), "seen": sum(p.presented > 0 for p, _ in sense_rows), "correct": sum(p.correct > 0 for p, _ in sense_rows), "pending": sum(p.pending_relearning for p, _ in sense_rows)}}

@router.get("/progress/pending-senses")
def pending_senses(db: DBSession, dataset_id: str, limit: int = Query(100, le=500)):
    rows = db.scalars(select(DictionarySense).join(DictionaryEntry).join(DictionarySenseProgress, DictionarySenseProgress.sense_id == DictionarySense.id).where(DictionaryEntry.dataset_id == dataset_id, DictionarySenseProgress.pending_relearning.is_(True)).order_by(DictionarySenseProgress.due_at).limit(limit)).all()
    return [_sense_payload(s, s.entry.lemma) for s in rows]

@router.get("/progress/difficult")
def difficult_entries(db: DBSession, dataset_id: str, limit: int = Query(100, le=500)):
    rows = db.execute(select(DictionaryEntry, DictionaryEntryProgress).join(DictionaryEntryProgress, DictionaryEntryProgress.entry_id == DictionaryEntry.id).where(DictionaryEntry.dataset_id == dataset_id).order_by(DictionaryEntryProgress.simple_correct, DictionaryEntryProgress.status).limit(limit)).all()
    return [{"entry": _entry_read(entry), "status": p.status, "correct": p.simple_correct, "exposures": p.study_exposures} for entry, p in rows]

@router.get("/progress/by-letter")
def progress_by_letter(db: DBSession, dataset_id: str):
    rows = db.execute(select(DictionaryEntry.lemma, DictionaryEntryProgress.study_exposures, DictionaryEntryProgress.status).join(DictionaryEntryProgress, DictionaryEntryProgress.entry_id == DictionaryEntry.id).where(DictionaryEntry.dataset_id == dataset_id)).all()
    result: dict[str, dict[str, int]] = {}
    for lemma, exposures, status in rows:
        letter = normalize_lemma(lemma)[:1].upper() or "#"
        bucket = result.setdefault(letter, {"total": 0, "studied": 0, "dominated": 0})
        bucket["total"] += 1; bucket["studied"] += exposures > 0; bucket["dominated"] += status == "dominado"
    return result

@router.get("/search")
def search(db: DBSession, q: str = Query(min_length=1), dataset_id: str | None = None, limit: int = Query(20, le=100)):
    stmt = select(DictionaryEntry).where(DictionaryEntry.active.is_(True), DictionaryEntry.normalized_lemma.contains(normalize_lemma(q))).order_by(DictionaryEntry.normalized_lemma).limit(limit)
    if dataset_id:
        stmt = stmt.where(DictionaryEntry.dataset_id == dataset_id)
    return [_entry_read(item) for item in db.scalars(stmt).all()]

@router.get("/imports/{dataset_id}/errors")
def import_errors(dataset_id: str, db: DBSession):
    dataset = db.get(DictionaryDataset, dataset_id)
    if not dataset: raise HTTPException(404, "Importación no encontrada")
    return {"dataset_id": dataset_id, "errors": dataset.source_metadata.get("errors", [])}

def _change_import_status(dataset_id: str, status: DictionaryDatasetStatus, db: DBSession):
    dataset = db.get(DictionaryDataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Importación no encontrada")
    if dataset.status == DictionaryDatasetStatus.ready and status != DictionaryDatasetStatus.superseded:
        raise HTTPException(409, "No se puede modificar un dataset listo")
    dataset.status = status
    db.commit()
    return import_status(dataset_id, db)

@router.post("/imports/{dataset_id}/pause")
def pause_import(dataset_id: str, db: DBSession):
    return _change_import_status(dataset_id, DictionaryDatasetStatus.validating, db)

@router.post("/imports/{dataset_id}/resume")
def resume_import(dataset_id: str, db: DBSession):
    return _change_import_status(dataset_id, DictionaryDatasetStatus.importing, db)

@router.post("/imports/{dataset_id}/cancel")
def cancel_import(dataset_id: str, db: DBSession):
    return _change_import_status(dataset_id, DictionaryDatasetStatus.failed, db)

def _change_session_status(session_id: str, status: SessionStatus, db: DBSession):
    session = db.get(StudySession, session_id)
    if not session or not session.session_type.startswith("dictionary_"):
        raise HTTPException(404, "Sesión no encontrada")
    if session.status == SessionStatus.completed:
        raise HTTPException(409, "La sesión ya terminó")
    session.status = status
    db.commit()
    return get_dictionary_session(session_id, db)

@router.post("/sessions/{session_id}/pause")
def pause_session(session_id: str, db: DBSession):
    return _change_session_status(session_id, SessionStatus.paused, db)

@router.post("/sessions/{session_id}/resume")
def resume_session(session_id: str, db: DBSession):
    return _change_session_status(session_id, SessionStatus.active, db)

@router.get("/sessions/{session_id}/report")
def session_report(session_id: str, db: DBSession):
    session = db.get(StudySession, session_id)
    if not session or not session.session_type.startswith("dictionary_"):
        raise HTTPException(404, "Sesión no encontrada")
    return {"id": session.id, "status": session.status, "mode": session.configuration.get("mode"), "total": len(session.item_order), "questions": session.question_count, "correct": session.correct_count, "incorrect": session.incorrect_count, "accuracy": round(session.correct_count / session.question_count, 4) if session.question_count else 0}
