from __future__ import annotations

import hashlib
import json
import re
from datetime import timedelta

import httpx
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session, selectinload

from backend.app.generation_schemas import (
    CandidateDraft,
    CandidateUpdate,
    GenerationContentType,
    GenerationRunRequest,
    GenerationSpec,
    ManualCandidateRequest,
    ParsedGeneration,
)
from backend.app.models import (
    CandidateStatus,
    Card,
    GeneratedCandidate,
    GenerationRequest,
    GenerationStatus,
    ItemStatus,
    KnowledgeItem,
    SourceCache,
    SourceReference,
    VerificationLevel,
    utc_now,
)
from backend.app.schemas import ItemCreate, SourceCreate
from backend.app.services.items import create_item
from backend.app.services.normalization import normalize_answer
from backend.app.services.ollama import OllamaError, OllamaLLMProvider
from backend.app.services.sources import (
    WIKIDATA_TEMPLATES,
    ExternalSourceError,
    MediaWikiSource,
    OpenTriviaDBSource,
    WikidataSource,
    WiktionarySource,
)
from backend.app.settings import Settings, get_settings


class AcquisitionError(RuntimeError):
    def __init__(self, message: str, request_id: str | None = None) -> None:
        super().__init__(message)
        self.request_id = request_id


CATEGORY_KEYWORDS = {
    "argentin": "historia_argentina",
    "tecnolog": "tecnologia",
    "program": "programacion",
    "cienc": "ciencia",
    "histori": "historia",
    "geograf": "geografia",
    "literatur": "literatura",
    "arte": "arte",
    "vocabular": "vocabulario",
    "palabra": "vocabulario",
}


def parse_generation_rules(text_value: str) -> ParsedGeneration:
    normalized = normalize_answer(text_value)
    count_match = re.search(r"\b([1-9]|[1-4][0-9]|50)\b", normalized)
    count = int(count_match.group(1)) if count_match else 10
    content_types: list[GenerationContentType] = []
    if any(word in normalized for word in ("palabra", "vocabulario", "termino")):
        content_types.append("vocabulary")
    if "rosco" in normalized:
        content_types.append("rosco")
    if any(word in normalized for word in ("pregunta", "trivia", "cuestionario")):
        content_types.append("trivia")
    if not content_types:
        content_types.append("trivia")
    categories = [
        category
        for keyword, category in CATEGORY_KEYWORDS.items()
        if keyword in normalized
    ]
    categories = list(dict.fromkeys(categories))
    difficulty_min, difficulty_max = 2, 4
    if any(word in normalized for word in ("facil", "basico", "inicial")):
        difficulty_min, difficulty_max = 1, 2
    elif any(word in normalized for word in ("dificil", "avanzado", "experto")):
        difficulty_min, difficulty_max = 4, 5
    elif "media" in normalized or "intermedio" in normalized:
        difficulty_min, difficulty_max = 2, 4
    exclude_mastered = not any(
        phrase in normalized for phrase in ("incluir dominado", "aunque ya")
    )
    warnings = [
        "Interpretación local por reglas. Revisá categorías y dificultad antes de consultar."
    ]
    return ParsedGeneration(
        spec=GenerationSpec(
            content_types=content_types,
            categories=categories,
            difficulty_min=difficulty_min,
            difficulty_max=difficulty_max,
            count=count,
            argentina_bias=0.3 if "argentin" in normalized else 0,
            technology_bias=0.3
            if any(word in normalized for word in ("tecnolog", "program"))
            else 0,
            exclude_mastered=exclude_mastered,
            require_sources=True,
            query=text_value,
        ),
        parser="rules",
        warnings=warnings,
    )


def parse_generation(
    text_value: str, *, use_ollama: bool, model: str | None
) -> ParsedGeneration:
    if not use_ollama:
        return parse_generation_rules(text_value)
    if not model:
        raise AcquisitionError("Elegí un modelo de Ollama para interpretar la solicitud.")
    settings = get_settings()
    try:
        spec = OllamaLLMProvider(
            settings.ollama_url, settings.ollama_timeout_seconds
        ).parse_spec(text_value, model)
    except OllamaError as exc:
        raise AcquisitionError(str(exc)) from exc
    return ParsedGeneration(spec=spec, parser="ollama")


def _cache_key(provider: str, request: GenerationRunRequest) -> str:
    serialized = json.dumps(
        request.model_dump(mode="json", exclude={"model", "translate_with_ollama"}),
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(f"{provider}:{serialized}".encode()).hexdigest()


def _cached_candidates(
    db: Session, provider: str, request: GenerationRunRequest
) -> list[CandidateDraft] | None:
    row = db.scalar(
        select(SourceCache).where(
            SourceCache.cache_key == _cache_key(provider, request),
            SourceCache.expires_at > utc_now(),
        )
    )
    if row is None:
        return None
    raw_items = row.payload.get("items")
    if not isinstance(raw_items, list):
        return None
    return [CandidateDraft.model_validate(item) for item in raw_items]


def _store_cache(
    db: Session,
    provider: str,
    request: GenerationRunRequest,
    candidates: list[CandidateDraft],
    settings: Settings,
) -> None:
    key = _cache_key(provider, request)
    row = db.get(SourceCache, key)
    payload = {"items": [item.model_dump(mode="json") for item in candidates]}
    expires_at = utc_now() + timedelta(hours=settings.source_cache_hours)
    if row:
        row.payload = payload
        row.expires_at = expires_at
        row.created_at = utc_now()
    else:
        db.add(
            SourceCache(
                cache_key=key,
                provider=provider,
                payload=payload,
                expires_at=expires_at,
            )
        )


def _fetch_external(
    db: Session, request: GenerationRunRequest, settings: Settings
) -> list[CandidateDraft]:
    cached = _cached_candidates(db, request.provider, request)
    if cached is not None:
        return cached
    with httpx.Client(
        timeout=settings.source_timeout_seconds,
        headers={
            "User-Agent": settings.http_user_agent,
            "Accept": "application/json",
        },
        follow_redirects=True,
    ) as client:
        if request.provider == "wikidata":
            candidates = WikidataSource(client).fetch(request)
        elif request.provider == "wikipedia":
            candidates = MediaWikiSource(
                client,
                wiki="es.wikipedia.org",
                name="wikipedia",
                license_name="CC BY-SA 4.0",
            ).fetch(request)
        elif request.provider == "wiktionary":
            candidates = WiktionarySource(client).fetch(request)
        elif request.provider == "open_trivia_db":
            candidates = OpenTriviaDBSource(client).fetch(request)
        else:
            raise AcquisitionError("El proveedor seleccionado no es una fuente externa.")
    _store_cache(db, request.provider, request, candidates, settings)
    return candidates


def _duplicate_matches(
    db: Session, draft: CandidateDraft
) -> list[dict[str, object]]:
    matches: dict[str, dict[str, object]] = {}

    def score_of(value: object) -> float:
        return float(value) if isinstance(value, (int, float)) else 0.0

    def add(item: KnowledgeItem, reason: str, score: float) -> None:
        current = matches.get(item.id)
        if current is None or score_of(current["score"]) < score:
            matches[item.id] = {
                "item_id": item.id,
                "title": item.title,
                "reason": reason,
                "score": score,
            }

    if draft.canonical_entity_id:
        items = db.scalars(
            select(KnowledgeItem).where(
                KnowledgeItem.canonical_entity_id == draft.canonical_entity_id
            )
        ).all()
        for item in items:
            add(item, "entity_id", 1.0)

    external_ids = [
        source.external_id for source in draft.sources if source.external_id
    ]
    if external_ids:
        items = db.scalars(
            select(KnowledgeItem)
            .join(SourceReference)
            .where(SourceReference.external_id.in_(external_ids))
        ).all()
        for item in items:
            add(item, "external_id", 1.0)

    normalized_answer = normalize_answer(draft.canonical_answer)
    items = db.scalars(
        select(KnowledgeItem).where(
            KnowledgeItem.normalized_answer == normalized_answer,
            KnowledgeItem.category == draft.category,
        )
    ).all()
    for item in items:
        add(item, "answer_category", 0.95)

    prompt = normalize_answer(draft.prompt)
    possible_prompts = db.scalars(
        select(KnowledgeItem).where(
            func.lower(KnowledgeItem.prompt) == draft.prompt.casefold()
        )
    ).all()
    for item in possible_prompts:
        if normalize_answer(item.prompt) == prompt:
            add(item, "prompt", 0.95)

    bind = db.get_bind()
    if inspect(bind).has_table("knowledge_items_fts"):
        tokens = [token for token in normalized_answer.split() if len(token) > 2][:6]
        if tokens:
            escaped_tokens = [token.replace('"', '""') for token in tokens]
            query = " OR ".join(f'"{token}"' for token in escaped_tokens)
            rows = db.execute(
                text(
                    """
                    SELECT k.id
                    FROM knowledge_items_fts f
                    JOIN knowledge_items k ON k.rowid = f.rowid
                    WHERE knowledge_items_fts MATCH :query
                    LIMIT 5
                    """
                ),
                {"query": query},
            ).scalars()
            for item_id in rows:
                fts_item = db.get(KnowledgeItem, str(item_id))
                if fts_item:
                    add(fts_item, "fts", 0.65)
    return sorted(
        matches.values(), key=lambda value: score_of(value["score"]), reverse=True
    )


def _candidate_model(
    request_id: str, provider: str, draft: CandidateDraft, db: Session
) -> GeneratedCandidate:
    return GeneratedCandidate(
        generation_request_id=request_id,
        source_provider=provider,
        kind=draft.kind,
        language=draft.language,
        title=draft.title,
        prompt=draft.prompt,
        canonical_answer=draft.canonical_answer,
        explanation=draft.explanation,
        category=draft.category,
        subcategory=draft.subcategory,
        difficulty=draft.difficulty,
        status=CandidateStatus.needs_review,
        verification_level=draft.verification_level,
        aliases=[alias.model_dump(mode="json") for alias in draft.aliases],
        sources=[source.model_dump(mode="json") for source in draft.sources],
        vocabulary=(
            draft.vocabulary.model_dump(mode="json") if draft.vocabulary else None
        ),
        canonical_entity_id=draft.canonical_entity_id,
        volatile=draft.volatile,
        valid_as_of=draft.valid_as_of,
        generated_by_llm=draft.generated_by_llm,
        translated=draft.translated,
        duplicate_candidates=_duplicate_matches(db, draft),
    )


def _is_already_reviewed(db: Session, draft: CandidateDraft) -> bool:
    return (
        db.scalar(
            select(Card.id)
            .join(KnowledgeItem)
            .where(
                KnowledgeItem.normalized_answer
                == normalize_answer(draft.canonical_answer),
                KnowledgeItem.category == draft.category,
                Card.last_reviewed_at.is_not(None),
            )
            .limit(1)
        )
        is not None
    )


def run_generation(db: Session, data: GenerationRunRequest) -> GenerationRequest:
    if data.provider == "manual":
        raise AcquisitionError("Usá el formulario de fuente manual.")
    request = GenerationRequest(
        original_text=data.original_text,
        spec=data.spec.model_dump(mode="json"),
        provider=data.provider,
        status=GenerationStatus.running,
        requested_count=data.spec.count,
        model_name=data.model,
    )
    db.add(request)
    db.flush()
    try:
        settings = get_settings()
        if data.provider == "ollama":
            if not data.model:
                raise AcquisitionError("Elegí un modelo de Ollama.")
            candidates = OllamaLLMProvider(
                settings.ollama_url, settings.ollama_timeout_seconds
            ).generate(data.spec, data.model)
        else:
            candidates = _fetch_external(db, data, settings)
        if data.translate_with_ollama:
            if not data.model:
                raise AcquisitionError("Elegí un modelo para traducir.")
            provider = OllamaLLMProvider(
                settings.ollama_url, settings.ollama_timeout_seconds
            )
            candidates = [provider.translate(candidate, data.model) for candidate in candidates]
        if data.spec.exclude_mastered:
            candidates = [
                candidate
                for candidate in candidates
                if not _is_already_reviewed(db, candidate)
            ]
        request.candidates = [
            _candidate_model(request.id, data.provider, candidate, db)
            for candidate in candidates
        ]
        request.generated_count = len(request.candidates)
        request.status = GenerationStatus.completed
        request.finished_at = utc_now()
        if not candidates:
            request.errors = ["La fuente no devolvió candidatos para estos filtros."]
        db.commit()
        return get_generation_request(db, request.id)
    except (AcquisitionError, ExternalSourceError, OllamaError, httpx.HTTPError) as exc:
        request.status = GenerationStatus.failed
        request.errors = [str(exc)]
        request.finished_at = utc_now()
        db.commit()
        raise AcquisitionError(str(exc), request.id) from exc


def create_manual_candidate(
    db: Session, data: ManualCandidateRequest
) -> GenerationRequest:
    source_list = list(data.sources)
    if data.source_url:
        source_list.append(
            SourceCreate(
                provider="Manual",
                url=data.source_url,
                title=data.source_title or str(data.source_url),
                license=None,
                language=data.language,
                verification_notes=data.notes,
                is_primary=True,
            )
        )
    draft = CandidateDraft.model_validate(
        {
            **data.model_dump(
                exclude={"source_url", "source_title", "notes", "sources"}
            ),
            "sources": source_list,
            "verification_level": VerificationLevel.unverified,
        }
    )
    request = GenerationRequest(
        original_text=data.notes or f"Fuente manual: {data.title}",
        spec={"content_types": [data.kind.value], "count": 1},
        provider="manual",
        status=GenerationStatus.completed,
        requested_count=1,
        generated_count=1,
        finished_at=utc_now(),
    )
    db.add(request)
    db.flush()
    request.candidates = [_candidate_model(request.id, "manual", draft, db)]
    db.commit()
    return get_generation_request(db, request.id)


def get_generation_request(db: Session, request_id: str) -> GenerationRequest:
    request = db.scalar(
        select(GenerationRequest)
        .where(GenerationRequest.id == request_id)
        .options(selectinload(GenerationRequest.candidates))
    )
    if request is None:
        raise AcquisitionError("Solicitud de generación no encontrada.")
    return request


def list_generation_requests(db: Session, limit: int = 20) -> list[GenerationRequest]:
    return list(
        db.scalars(
            select(GenerationRequest)
            .options(selectinload(GenerationRequest.candidates))
            .order_by(GenerationRequest.created_at.desc())
            .limit(limit)
        ).all()
    )


def get_candidate(db: Session, candidate_id: str) -> GeneratedCandidate:
    candidate = db.get(GeneratedCandidate, candidate_id)
    if candidate is None:
        raise AcquisitionError("Candidato no encontrado.")
    return candidate


def candidate_as_draft(candidate: GeneratedCandidate) -> CandidateDraft:
    return CandidateDraft.model_validate(
        {
            "kind": candidate.kind,
            "language": candidate.language,
            "title": candidate.title,
            "prompt": candidate.prompt,
            "canonical_answer": candidate.canonical_answer,
            "explanation": candidate.explanation,
            "category": candidate.category,
            "subcategory": candidate.subcategory,
            "difficulty": candidate.difficulty,
            "verification_level": candidate.verification_level,
            "aliases": candidate.aliases,
            "sources": candidate.sources,
            "vocabulary": candidate.vocabulary,
            "canonical_entity_id": candidate.canonical_entity_id,
            "volatile": candidate.volatile,
            "valid_as_of": candidate.valid_as_of,
            "generated_by_llm": candidate.generated_by_llm,
            "translated": candidate.translated,
        }
    )


def update_candidate(
    db: Session, candidate: GeneratedCandidate, data: CandidateUpdate
) -> GeneratedCandidate:
    if candidate.status != CandidateStatus.needs_review:
        raise AcquisitionError("Solo se pueden editar candidatos pendientes.")
    updates = data.model_dump(exclude_unset=True, mode="json")
    for key, value in updates.items():
        setattr(candidate, key, value)
    candidate.duplicate_candidates = _duplicate_matches(
        db, candidate_as_draft(candidate)
    )
    db.commit()
    db.refresh(candidate)
    return candidate


def approve_candidate(
    db: Session, candidate: GeneratedCandidate
) -> KnowledgeItem:
    if candidate.status != CandidateStatus.needs_review:
        raise AcquisitionError("El candidato ya fue revisado.")
    draft = candidate_as_draft(candidate)
    verification = draft.verification_level
    if (
        draft.generated_by_llm
        or draft.translated
        or verification == VerificationLevel.unverified
    ):
        verification = VerificationLevel.manual
    item = create_item(
        db,
        ItemCreate(
            kind=draft.kind,
            language=draft.language,
            title=draft.title,
            prompt=draft.prompt,
            canonical_answer=draft.canonical_answer,
            explanation=draft.explanation,
            category=draft.category,
            subcategory=draft.subcategory,
            difficulty=draft.difficulty,
            status=ItemStatus.verified,
            verification_level=verification,
            aliases=draft.aliases,
            sources=draft.sources,
            vocabulary=draft.vocabulary,
            canonical_entity_id=draft.canonical_entity_id,
            volatile=draft.volatile,
            valid_as_of=draft.valid_as_of,
            tags=["adquisicion", candidate.source_provider],
            create_card=True,
        ),
        commit=False,
    )
    candidate.status = CandidateStatus.approved
    candidate.reviewed_at = utc_now()
    candidate.promoted_item_id = item.id
    db.commit()
    return item


def reject_candidate(
    db: Session, candidate: GeneratedCandidate
) -> GeneratedCandidate:
    if candidate.status != CandidateStatus.needs_review:
        raise AcquisitionError("El candidato ya fue revisado.")
    candidate.status = CandidateStatus.rejected
    candidate.reviewed_at = utc_now()
    db.commit()
    db.refresh(candidate)
    return candidate


def wikidata_template_names() -> list[str]:
    return list(WIKIDATA_TEMPLATES)
