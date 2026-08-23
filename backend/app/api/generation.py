from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from backend.app.api.dependencies import DBSession
from backend.app.api.items import item_options
from backend.app.generation_schemas import (
    CandidateList,
    CandidateRead,
    CandidateUpdate,
    GenerationRequestRead,
    GenerationRunRequest,
    ManualCandidateRequest,
    OllamaStatus,
    ParsedGeneration,
    ParseGenerationRequest,
    SourceCapabilities,
)
from backend.app.models import CandidateStatus, GeneratedCandidate, KnowledgeItem
from backend.app.schemas import ItemRead
from backend.app.services.acquisition import (
    AcquisitionError,
    approve_candidate,
    create_manual_candidate,
    get_candidate,
    get_generation_request,
    list_generation_requests,
    parse_generation,
    reject_candidate,
    run_generation,
    update_candidate,
    wikidata_template_names,
)
from backend.app.services.ollama import OllamaLLMProvider
from backend.app.settings import get_settings

router = APIRouter(prefix="/generation", tags=["generation"])
ollama_router = APIRouter(prefix="/ollama", tags=["ollama"])


def _error(exc: AcquisitionError, code: int = 409) -> HTTPException:
    suffix = f" Solicitud: {exc.request_id}." if exc.request_id else ""
    return HTTPException(status_code=code, detail=f"{exc}{suffix}")


@router.post("/parse", response_model=ParsedGeneration)
def parse_request(data: ParseGenerationRequest) -> ParsedGeneration:
    try:
        return parse_generation(
            data.text, use_ollama=data.use_ollama, model=data.model
        )
    except AcquisitionError as exc:
        raise _error(exc) from exc


@router.get("/capabilities", response_model=SourceCapabilities)
def capabilities() -> SourceCapabilities:
    settings = get_settings()
    ollama = OllamaLLMProvider(
        settings.ollama_url, settings.ollama_timeout_seconds
    ).status()
    return SourceCapabilities(
        providers=[
            "wikidata",
            "wikipedia",
            "wiktionary",
            "open_trivia_db",
            "ollama",
            "manual",
        ],
        wikidata_templates=wikidata_template_names(),
        manual_references=[
            {"name": "DLE — RAE", "url": "https://dle.rae.es/"},
            {"name": "DPD — RAE", "url": "https://www.rae.es/dpd/"},
            {"name": "CORPES XXI", "url": "https://www.rae.es/corpes/"},
            {"name": "Datos Argentina", "url": "https://datos.gob.ar/"},
            {
                "name": "Presidentes — Casa Rosada",
                "url": "https://www.casarosada.gob.ar/nuestro-pais/presidentes",
            },
        ],
        ollama=ollama,
    )


@router.post(
    "/run",
    response_model=GenerationRequestRead,
    status_code=status.HTTP_201_CREATED,
)
def run(data: GenerationRunRequest, db: DBSession) -> object:
    try:
        return run_generation(db, data)
    except AcquisitionError as exc:
        raise _error(exc) from exc


@router.post(
    "/manual",
    response_model=GenerationRequestRead,
    status_code=status.HTTP_201_CREATED,
)
def manual(data: ManualCandidateRequest, db: DBSession) -> object:
    try:
        return create_manual_candidate(db, data)
    except AcquisitionError as exc:
        raise _error(exc) from exc


@router.get("/requests", response_model=list[GenerationRequestRead])
def requests(db: DBSession, limit: int = Query(default=20, ge=1, le=100)) -> object:
    return list_generation_requests(db, limit)


@router.get("/candidates", response_model=CandidateList)
def candidates(
    db: DBSession,
    candidate_status: Annotated[
        CandidateStatus | None, Query(alias="status")
    ] = None,
    provider: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> CandidateList:
    filters = []
    if candidate_status:
        filters.append(GeneratedCandidate.status == candidate_status)
    if provider:
        filters.append(GeneratedCandidate.source_provider == provider)
    total = db.scalar(select(func.count(GeneratedCandidate.id)).where(*filters)) or 0
    needs_review = (
        db.scalar(
            select(func.count(GeneratedCandidate.id)).where(
                GeneratedCandidate.status == CandidateStatus.needs_review
            )
        )
        or 0
    )
    items = db.scalars(
        select(GeneratedCandidate)
        .where(*filters)
        .order_by(GeneratedCandidate.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return CandidateList(items=list(items), total=total, needs_review=needs_review)


@router.patch("/candidates/{candidate_id}", response_model=CandidateRead)
def patch_candidate(
    candidate_id: str, data: CandidateUpdate, db: DBSession
) -> object:
    try:
        return update_candidate(db, get_candidate(db, candidate_id), data)
    except AcquisitionError as exc:
        raise _error(exc) from exc


@router.post("/candidates/{candidate_id}/approve", response_model=ItemRead)
def approve(candidate_id: str, db: DBSession) -> KnowledgeItem:
    try:
        item = approve_candidate(db, get_candidate(db, candidate_id))
        loaded = db.scalar(
            select(KnowledgeItem)
            .where(KnowledgeItem.id == item.id)
            .options(*item_options())
        )
        if loaded is None:
            raise AcquisitionError("No se pudo recuperar el conocimiento aprobado.")
        return loaded
    except AcquisitionError as exc:
        raise _error(exc) from exc


@router.post("/candidates/{candidate_id}/reject", response_model=CandidateRead)
def reject(candidate_id: str, db: DBSession) -> object:
    try:
        return reject_candidate(db, get_candidate(db, candidate_id))
    except AcquisitionError as exc:
        raise _error(exc) from exc


@router.get("/{request_id}", response_model=GenerationRequestRead)
def read_request(request_id: str, db: DBSession) -> object:
    try:
        return get_generation_request(db, request_id)
    except AcquisitionError as exc:
        raise _error(exc, 404) from exc


def _ollama_status() -> OllamaStatus:
    settings = get_settings()
    return OllamaLLMProvider(
        settings.ollama_url, settings.ollama_timeout_seconds
    ).status()


@ollama_router.get("/models", response_model=OllamaStatus)
def ollama_models() -> OllamaStatus:
    return _ollama_status()


@ollama_router.post("/test", response_model=OllamaStatus)
def test_ollama() -> OllamaStatus:
    return _ollama_status()
