from fastapi.testclient import TestClient

ITEM = {
    "kind": "place",
    "title": "Capital de Eslovenia",
    "prompt": "¿Cuál es la capital de Eslovenia?",
    "canonical_answer": "Liubliana",
    "explanation": "No confundir con Bratislava.",
    "category": "geografia",
    "difficulty": 3,
    "status": "verified",
    "verification_level": "manual",
    "aliases": [{"alias": "Ljubljana"}],
    "sources": [
        {
            "provider": "Manual",
            "url": "https://example.com/source",
            "title": "Fuente de prueba",
            "is_primary": True,
        }
    ],
}


def test_vertical_review_flow(client: TestClient) -> None:
    created = client.post("/api/items", json=ITEM)
    assert created.status_code == 201
    item = created.json()
    assert item["cards"][0]["active"] is True

    due = client.get("/api/reviews/due").json()
    assert len(due) == 1
    card = due[0]
    session_response = client.post(
        "/api/reviews/sessions",
        json={"session_type": "daily_review", "configuration": {}},
    )
    assert session_response.status_code == 201
    session_id = session_response.json()["id"]

    evaluation = client.post(
        f"/api/reviews/{card['id']}/answer",
        json={"answer": "Ljubljana", "response_time_ms": 1250},
    )
    assert evaluation.status_code == 200
    assert evaluation.json()["classification"] == "correct"

    rated = client.post(
        f"/api/reviews/{card['id']}/rate",
        json={
            "rating": "good",
            "user_answer": "Ljubljana",
            "classification": "correct",
            "response_time_ms": 1250,
            "session_id": session_id,
        },
    )
    assert rated.status_code == 200
    assert rated.json()["card"]["last_reviewed_at"] is not None

    finished = client.post(f"/api/reviews/sessions/{session_id}/finish")
    assert finished.status_code == 200
    assert finished.json()["question_count"] == 1
    assert finished.json()["correct_count"] == 1
    assert finished.json()["duration_ms"] == 1250

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["reviewed_today"] == 1
    assert dashboard["accuracy_30d"] == 100


def test_unverified_item_does_not_enter_review(client: TestClient) -> None:
    payload = {**ITEM, "status": "needs_review", "verification_level": "unverified"}
    created = client.post("/api/items", json=payload)
    assert created.status_code == 201
    assert created.json()["cards"][0]["active"] is False
    assert client.get("/api/reviews/due").json() == []
