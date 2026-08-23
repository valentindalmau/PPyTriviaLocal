from fastapi import APIRouter, HTTPException, Response, status

from backend.app.api.dependencies import DBSession
from backend.app.models import DuplicateResolution, KnowledgeRelation
from backend.app.quality_schemas import (
    DuplicatePair,
    DuplicateResolutionRead,
    DuplicateResolutionRequest,
    EmbeddingRefreshRequest,
    EmbeddingRefreshResult,
    QualityOverview,
    RelationCreate,
    RelationRead,
    ReviewHistoryEntry,
)
from backend.app.services.quality import (
    QualityError,
    create_relation,
    duplicate_pairs,
    list_relations,
    quality_overview,
    refresh_embeddings,
    resolve_duplicate,
    review_history,
)

router = APIRouter(prefix="/quality", tags=["quality"])


def conflict(exc: QualityError) -> HTTPException:
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/overview", response_model=QualityOverview)
def overview(db: DBSession) -> QualityOverview:
    return quality_overview(db)


@router.get("/duplicates", response_model=list[DuplicatePair])
def duplicates(db: DBSession) -> list[DuplicatePair]:
    return duplicate_pairs(db)


@router.post("/duplicates/resolve", response_model=DuplicateResolutionRead)
def resolve(
    data: DuplicateResolutionRequest, db: DBSession
) -> DuplicateResolution:
    try:
        return resolve_duplicate(db, data)
    except QualityError as exc:
        raise conflict(exc) from exc


@router.post("/embeddings/refresh", response_model=EmbeddingRefreshResult)
def embeddings(
    data: EmbeddingRefreshRequest, db: DBSession
) -> EmbeddingRefreshResult:
    try:
        return refresh_embeddings(db, data.model, data.limit)
    except QualityError as exc:
        raise conflict(exc) from exc


@router.get("/items/{item_id}/relations", response_model=list[RelationRead])
def relations(item_id: str, db: DBSession) -> list[RelationRead]:
    return list_relations(db, item_id)


@router.post(
    "/items/{item_id}/relations",
    response_model=RelationRead,
    status_code=status.HTTP_201_CREATED,
)
def add_relation(
    item_id: str, data: RelationCreate, db: DBSession
) -> RelationRead:
    try:
        relation = create_relation(
            db, item_id, data.target_item_id, data.relation_type
        )
    except QualityError as exc:
        raise conflict(exc) from exc
    return next(
        row for row in list_relations(db, item_id) if row.id == relation.id
    )


@router.delete("/relations/{relation_id}", status_code=204)
def remove_relation(relation_id: str, db: DBSession) -> Response:
    relation = db.get(KnowledgeRelation, relation_id)
    if relation is None:
        raise HTTPException(status_code=404, detail="Relación no encontrada")
    db.delete(relation)
    db.commit()
    return Response(status_code=204)


@router.get(
    "/items/{item_id}/history", response_model=list[ReviewHistoryEntry]
)
def history(item_id: str, db: DBSession) -> list[ReviewHistoryEntry]:
    return review_history(db, item_id)
