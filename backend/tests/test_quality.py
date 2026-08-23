from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


def item_payload(
    title: str,
    prompt: str,
    *,
    answer: str = "Ada Lovelace",
    volatile: bool = False,
    valid_as_of: str | None = None,
) -> dict[str, object]:
    return {
        "kind": "person",
        "title": title,
        "prompt": prompt,
        "canonical_answer": answer,
        "explanation": "Dato de prueba verificable.",
        "category": "tecnologia",
        "difficulty": 3,
        "status": "verified",
        "verification_level": "manual",
        "volatile": volatile,
        "valid_as_of": valid_as_of,
        "sources": [
            {
                "provider": "Manual",
                "url": f"https://example.com/{title.replace(' ', '-').lower()}",
                "title": "Fuente de prueba",
            }
        ],
    }


def test_duplicate_resolution_and_quality_overview(client: TestClient) -> None:
    first = client.post(
        "/api/items",
        json=item_payload("Ada", "¿Quién fue la primera programadora?"),
    ).json()
    second = client.post(
        "/api/items",
        json=item_payload(
            "Ada Lovelace",
            "¿A quién se considera la primera programadora?",
        ),
    ).json()

    duplicates = client.get("/api/quality/duplicates")
    assert duplicates.status_code == 200
    pair = next(
        candidate
        for candidate in duplicates.json()
        if {candidate["first"]["id"], candidate["second"]["id"]}
        == {first["id"], second["id"]}
    )
    assert "answer_category" in {
        signal["reason"] for signal in pair["signals"]
    }

    resolution = client.post(
        "/api/quality/duplicates/resolve",
        json={
            "primary_item_id": first["id"],
            "secondary_item_id": second["id"],
            "action": "contrast",
        },
    )
    assert resolution.status_code == 200
    assert client.get("/api/quality/duplicates").json() == []
    relations = client.get(
        f"/api/quality/items/{first['id']}/relations"
    ).json()
    assert len(relations) == 2
    assert {row["relation_type"] for row in relations} == {"confusable_with"}

    overview = client.get("/api/quality/overview")
    assert overview.status_code == 200
    assert overview.json()["relation_count"] == 2
    assert overview.json()["duplicate_count"] == 0


def test_stale_volatile_content_is_blocked_until_revalidated(
    client: TestClient,
) -> None:
    old = (datetime.now(UTC) - timedelta(days=120)).isoformat()
    stale = client.post(
        "/api/items",
        json=item_payload(
            "Cargo actual",
            "¿Quién ocupa actualmente el cargo?",
            answer="Persona X",
            volatile=True,
            valid_as_of=old,
        ),
    ).json()
    stable = client.post(
        "/api/items",
        json=item_payload(
            "Concepto estable",
            "¿Quién desarrolló el primer algoritmo?",
        ),
    ).json()

    due = client.get("/api/reviews/due").json()
    assert {row["knowledge_item_id"] for row in due} == {stable["id"]}
    overview = client.get("/api/quality/overview").json()
    assert [row["id"] for row in overview["stale_volatile"]] == [stale["id"]]

    refreshed = client.patch(
        f"/api/items/{stale['id']}",
        json={"valid_as_of": datetime.now(UTC).isoformat()},
    )
    assert refreshed.status_code == 200
    assert {row["knowledge_item_id"] for row in client.get("/api/reviews/due").json()} == {
        stable["id"],
        stale["id"],
    }


def test_full_export_and_review_csv(client: TestClient) -> None:
    client.post(
        "/api/items",
        json=item_payload("Exportable", "¿Qué conocimiento se exporta?"),
    )
    exported = client.get("/api/export/json")
    assert exported.status_code == 200
    assert exported.json()["version"] == 2
    assert "memory_state" in exported.json()
    assert len(exported.json()["memory_state"]["cards"]) == 1

    history = client.get("/api/export/reviews.csv")
    assert history.status_code == 200
    assert "reviewed_at,item_id,title" in history.text
