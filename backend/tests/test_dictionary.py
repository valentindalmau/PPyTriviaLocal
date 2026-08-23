from fastapi.testclient import TestClient

def test_dictionary_import_preserves_senses_and_practice(client: TestClient) -> None:
    response = client.post("/api/dictionary/imports", json={
        "expected_entry_count": 2,
        "entries": [
            {"lemma": "casa", "homograph_number": 1, "senses": [{"definition": "Edificio"}, {"definition": "Familia"}]},
            {"lemma": "casa", "homograph_number": 2, "senses": [{"definition": "Forma verbal"}]},
        ],
    })
    assert response.status_code == 200
    imported = response.json()
    assert imported["entries"] == 2
    assert imported["senses"] == 3
    session = client.post("/api/dictionary/practice/sessions", json={"dataset_id": imported["dataset_id"], "limit": 2}).json()
    answer = client.post(f"/api/dictionary/practice/sessions/{session['id']}/answer", json={"answer": "casa"})
    assert answer.status_code == 200
    assert answer.json()["correct"] is True

    search = client.get("/api/dictionary/search", params={"q": "cas", "dataset_id": imported["dataset_id"]})
    assert search.status_code == 200
    assert len(search.json()) == 2
    paused = client.post(f"/api/dictionary/sessions/{session['id']}/pause")
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"
    resumed = client.post(f"/api/dictionary/sessions/{session['id']}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "active"
