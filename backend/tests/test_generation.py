import httpx
import pytest
from backend.app.generation_schemas import (
    CandidateDraft,
    GenerationRunRequest,
    GenerationSpec,
)
from backend.app.models import (
    CandidateStatus,
    GenerationStatus,
    ItemKind,
    ItemStatus,
    VerificationLevel,
)
from backend.app.schemas import SourceCreate
from backend.app.services import acquisition
from backend.app.services.acquisition import parse_generation_rules, run_generation
from backend.app.services.sources import (
    MediaWikiSource,
    OpenTriviaDBSource,
    WikidataSource,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def mock_client(payload: dict[str, object]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload, request=request)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_rule_parser_builds_structured_spec() -> None:
    parsed = parse_generation_rules(
        "Dame 15 palabras cultas argentinas de dificultad media"
    )
    assert parsed.parser == "rules"
    assert parsed.spec.count == 15
    assert parsed.spec.content_types == ["vocabulary"]
    assert {"vocabulario", "historia_argentina"} <= set(parsed.spec.categories)
    assert parsed.spec.difficulty_min == 2
    assert parsed.spec.require_sources is True


def test_wikidata_source_preserves_structured_provenance() -> None:
    payload: dict[str, object] = {
        "results": {
            "bindings": [
                {
                    "subject": {"value": "http://www.wikidata.org/entity/Q414"},
                    "subjectLabel": {"value": "Argentina"},
                    "answer": {"value": "http://www.wikidata.org/entity/Q1486"},
                    "answerLabel": {"value": "Buenos Aires"},
                }
            ]
        }
    }
    client = mock_client(payload)
    try:
        candidates = WikidataSource(client).fetch(
            GenerationRunRequest(
                spec=GenerationSpec(count=1),
                provider="wikidata",
                wikidata_template="countries_capitals",
            )
        )
    finally:
        client.close()
    assert len(candidates) == 1
    assert candidates[0].canonical_answer == "Buenos Aires"
    assert candidates[0].canonical_entity_id == "Q1486"
    assert candidates[0].verification_level == VerificationLevel.single_source
    assert candidates[0].sources[0].external_id == "Q414"
    assert candidates[0].sources[0].license == "CC0 1.0"


def test_mediawiki_and_open_trivia_clean_external_payloads() -> None:
    wiki_payload: dict[str, object] = {
        "query": {
            "pages": [
                {
                    "pageid": 10,
                    "title": "Atomicidad",
                    "extract": "Propiedad de una transacción.   Todo ocurre o nada ocurre.",
                    "fullurl": "https://es.wikipedia.org/wiki/Atomicidad",
                }
            ]
        }
    }
    wiki_client = mock_client(wiki_payload)
    try:
        wiki = MediaWikiSource(
            wiki_client,
            wiki="es.wikipedia.org",
            name="wikipedia",
            license_name="CC BY-SA 4.0",
        ).fetch(
            GenerationRunRequest(
                spec=GenerationSpec(count=1, query="atomicidad"),
                provider="wikipedia",
            )
        )
    finally:
        wiki_client.close()
    assert wiki[0].canonical_answer == "Atomicidad"
    assert "  " not in wiki[0].explanation
    assert wiki[0].verification_level == VerificationLevel.unverified

    trivia_payload: dict[str, object] = {
        "response_code": 0,
        "results": [
            {
                "category": "Science &amp; Nature",
                "type": "multiple",
                "difficulty": "medium",
                "question": "What is H&lt;sub&gt;2&lt;/sub&gt;O?",
                "correct_answer": "Water &amp; ice",
            }
        ],
    }
    trivia_client = mock_client(trivia_payload)
    try:
        trivia = OpenTriviaDBSource(trivia_client).fetch(
            GenerationRunRequest(
                spec=GenerationSpec(count=1),
                provider="open_trivia_db",
            )
        )
    finally:
        trivia_client.close()
    assert trivia[0].canonical_answer == "Water & ice"
    assert trivia[0].language == "en"
    assert trivia[0].sources[0].license == "CC BY-SA 4.0"


def test_generation_run_keeps_candidates_out_of_active_library(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_fetch(
        db_session: Session,
        request: GenerationRunRequest,
        settings: object,
    ) -> list[CandidateDraft]:
        del db_session, request, settings
        return [
            CandidateDraft(
                kind=ItemKind.fact,
                title="Candidato",
                prompt="¿Respuesta?",
                canonical_answer="Controlada",
                category="tests",
                verification_level=VerificationLevel.single_source,
                sources=[
                    SourceCreate(
                        provider="Wikidata",
                        url="https://www.wikidata.org/wiki/Q1",
                        title="Q1",
                        external_id="Q1",
                        license="CC0 1.0",
                    )
                ],
            )
        ]

    monkeypatch.setattr(acquisition, "_fetch_external", fake_fetch)
    result = run_generation(
        db,
        GenerationRunRequest(
            original_text="Una pregunta",
            spec=GenerationSpec(count=1),
            provider="wikidata",
        ),
    )
    assert result.status == GenerationStatus.completed
    assert result.generated_count == 1
    assert result.candidates[0].status == CandidateStatus.needs_review
    assert result.candidates[0].promoted_item_id is None


def test_manual_review_approves_and_detects_duplicate(client: TestClient) -> None:
    item = client.post(
        "/api/items",
        json={
            "kind": "fact",
            "title": "Existente",
            "prompt": "¿Capital existente?",
            "canonical_answer": "Buenos Aires",
            "category": "geografia",
            "difficulty": 2,
            "status": "verified",
            "verification_level": "manual",
            "create_card": True,
        },
    )
    assert item.status_code == 201

    created = client.post(
        "/api/generation/manual",
        json={
            "kind": "fact",
            "title": "Capital argentina",
            "prompt": "¿Cuál es la capital de Argentina?",
            "canonical_answer": "Buenos Aires",
            "explanation": "Dato para revisar.",
            "category": "geografia",
            "difficulty": 2,
            "verification_level": "unverified",
            "source_url": "https://datos.gob.ar/",
            "source_title": "Datos Argentina",
            "notes": "Carga manual de prueba.",
        },
    )
    assert created.status_code == 201
    candidate = created.json()["candidates"][0]
    assert candidate["status"] == "needs_review"
    assert any(
        match["reason"] == "answer_category"
        for match in candidate["duplicate_candidates"]
    )

    approved = client.post(
        f"/api/generation/candidates/{candidate['id']}/approve"
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == ItemStatus.verified
    assert body["verification_level"] == "manual"
    assert body["cards"][0]["active"] is True

    second_approval = client.post(
        f"/api/generation/candidates/{candidate['id']}/approve"
    )
    assert second_approval.status_code == 409


def test_review_candidate_can_be_edited_and_rejected(client: TestClient) -> None:
    created = client.post(
        "/api/generation/manual",
        json={
            "kind": "concept",
            "title": "Borrador",
            "prompt": "Pregunta inicial",
            "canonical_answer": "Respuesta",
            "category": "tests",
            "difficulty": 3,
            "verification_level": "unverified",
        },
    ).json()
    candidate_id = created["candidates"][0]["id"]
    edited = client.patch(
        f"/api/generation/candidates/{candidate_id}",
        json={"prompt": "Pregunta corregida", "difficulty": 4},
    )
    assert edited.status_code == 200
    assert edited.json()["prompt"] == "Pregunta corregida"
    rejected = client.post(
        f"/api/generation/candidates/{candidate_id}/reject"
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
