from backend.app.services.competitive import _rosco_normalize
from fastapi.testclient import TestClient


def _seed(client: TestClient) -> None:
    response = client.post("/api/import/diagnostic")
    assert response.status_code == 200
    assert response.json()["created"] >= 10


def test_trivia_records_confidence_fsrs_and_report(client: TestClient) -> None:
    _seed(client)
    created = client.post(
        "/api/competitive/sessions",
        json={
            "mode": "trivia",
            "count": 2,
            "categories": ["tecnologia"],
            "timed_seconds": 60,
        },
    )
    assert created.status_code == 201
    state = created.json()
    question = state["question"]
    item = client.get(f"/api/items/{question['key']}").json()

    answered = client.post(
        f"/api/competitive/sessions/{state['id']}/answer",
        json={
            "answer": item["canonical_answer"],
            "confidence": 5,
            "response_time_ms": 2500,
        },
    )
    assert answered.status_code == 200
    result = answered.json()
    assert result["classification"] == "correct"
    assert result["cognitive_outcome"] == "secure"
    assert result["score_delta"] > 100
    assert result["sources"]

    client.post(f"/api/competitive/sessions/{state['id']}/finish")
    report = client.get(
        f"/api/competitive/sessions/{state['id']}/report"
    ).json()
    assert report["attempts"] == 1
    assert report["secure"] == 1
    assert report["categories"][0]["category"] == "tecnologia"


def test_diagnostic_can_pause_and_resume(client: TestClient) -> None:
    _seed(client)
    state = client.post(
        "/api/competitive/sessions",
        json={"mode": "diagnostic", "count": 3},
    ).json()
    paused = client.post(
        f"/api/competitive/sessions/{state['id']}/pause"
    )
    assert paused.json()["status"] == "paused"

    resumable = client.get(
        "/api/competitive/sessions?mode=diagnostic&status=paused"
    ).json()
    assert [session["id"] for session in resumable] == [state["id"]]

    resumed = client.post(
        f"/api/competitive/sessions/{state['id']}/resume"
    )
    assert resumed.json()["status"] == "active"
    assert resumed.json()["question"]["key"] == state["question"]["key"]


def test_rosco_passes_to_second_round_then_closes(client: TestClient) -> None:
    _seed(client)
    state = client.post(
        "/api/competitive/sessions",
        json={"mode": "rosco", "count": 1, "letters": ["A"]},
    ).json()
    assert state["question"]["letter"] == "A"

    second_round = client.post(
        f"/api/competitive/sessions/{state['id']}/pass",
        json={"response_time_ms": 800},
    ).json()
    assert second_round["round_number"] == 2
    assert second_round["status"] == "active"

    completed = client.post(
        f"/api/competitive/sessions/{state['id']}/pass",
        json={"response_time_ms": 500},
    ).json()
    assert completed["status"] == "completed"
    assert completed["unknown_count"] == 1


def test_chronology_and_association_challenges_are_scored(
    client: TestClient,
) -> None:
    chronology = client.post(
        "/api/competitive/sessions",
        json={
            "mode": "chronology",
            "count": 1,
            "categories": ["cultura_general"],
        },
    ).json()
    result = client.post(
        f"/api/competitive/sessions/{chronology['id']}/answer",
        json={
            "answer": [
                "milan",
                "magna_carta",
                "tordesillas",
                "westfalia",
                "waterloo",
            ],
            "confidence": 4,
            "response_time_ms": 9000,
        },
    )
    assert result.status_code == 200
    assert result.json()["classification"] == "correct"
    assert result.json()["next_state"]["status"] == "completed"

    association = client.post(
        "/api/competitive/sessions",
        json={"mode": "association", "count": 1},
    )
    assert association.status_code == 201
    assert "left" in association.json()["question"]["payload"]
    assert "right" in association.json()["question"]["payload"]


def test_competitive_analytics_distinguishes_fragile_and_unknown(
    client: TestClient,
) -> None:
    _seed(client)
    state = client.post(
        "/api/competitive/sessions",
        json={"mode": "diagnostic", "count": 2},
    ).json()
    client.post(
        f"/api/competitive/sessions/{state['id']}/answer",
        json={
            "answer": "respuesta totalmente incorrecta",
            "confidence": 1,
            "response_time_ms": 1200,
        },
    )
    analytics = client.get("/api/competitive/analytics").json()
    assert analytics["total_attempts"] == 1
    assert analytics["unknown_rate"] == 100


def test_rosco_normalization_preserves_enye() -> None:
    assert _rosco_normalize("Ñ") == "ñ"
    assert _rosco_normalize("náufrago") == "naufrago"
    assert _rosco_normalize("niño") == "niño"
