import json
import sys
from collections import Counter
from pathlib import Path

import pytest
from backend.app.api import transfer
from backend.app.settings import PROJECT_ROOT
from fastapi.testclient import TestClient

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from rosco_filters import (
    family_key,
    has_dangling_reference,
    leaks_answer,
)

CORPUS = PROJECT_ROOT / "seed" / "competitive_knowledge.json"


def load_corpus() -> list[dict]:
    payload = json.loads(CORPUS.read_text(encoding="utf-8"))
    items: list[dict] = payload["items"]
    return items


def test_packaged_competitive_corpus_is_useful_and_traceable() -> None:
    items = load_corpus()
    vocabulary = [item for item in items if item["kind"] == "vocabulary"]
    trivia = [item for item in items if item["kind"] == "question"]
    assert len(items) >= 2_500
    assert len(vocabulary) >= 1_500
    assert len(trivia) >= 800
    assert all(item["sources"] for item in items)
    assert all(item["status"] == "verified" for item in items)
    letters = Counter(
        item["vocabulary"]["starts_with_letter"] or item["vocabulary"]["contains_letter"]
        for item in vocabulary
    )
    assert set(letters) == set("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ")
    # La W tiene poco material honesto en español; el resto no tiene excusa.
    assert min(letters.values()) >= 25
    assert sorted(letters.values())[1] >= 50
    # La veda apunta a preguntas de memorización mecánica, no a una definición
    # de rosco que menciona el número atómico al describir el elemento.
    questions = [item["prompt"].casefold() for item in trivia]
    assert not any("elemento número" in prompt for prompt in questions)
    assert not any("número atómico" in prompt for prompt in questions)


def test_rosco_definitions_are_playable() -> None:
    """Una definición que filtra la raíz o cuelga de un antecedente no enseña nada."""
    vocabulary = [item for item in load_corpus() if item["kind"] == "vocabulary"]
    leaking = [
        item["vocabulary"]["word"]
        for item in vocabulary
        if leaks_answer(item["vocabulary"]["word"], item["vocabulary"]["definition"])
    ]
    dangling = [
        item["vocabulary"]["word"]
        for item in vocabulary
        if has_dangling_reference(item["vocabulary"]["definition"])
    ]
    assert leaking == [], f"definiciones que filtran la respuesta: {leaking[:10]}"
    assert dangling == [], f"definiciones sin antecedente: {dangling[:10]}"


def test_rosco_has_one_word_per_derivational_family() -> None:
    """`enseñar`, `enseñanza` y `enseñado` ocupando tres casilleros es desperdicio."""
    vocabulary = [item for item in load_corpus() if item["kind"] == "vocabulary"]
    families = Counter(family_key(item["vocabulary"]["word"]) for item in vocabulary)
    repeated = {key: count for key, count in families.items() if count > 1}
    assert repeated == {}, f"familias repetidas: {list(repeated)[:10]}"


def test_trivia_is_calibrated_and_typable() -> None:
    """Sin alias ni variación de dificultad, la trivia mide tipeo y no conocimiento."""
    trivia = [item for item in load_corpus() if item["kind"] == "question"]
    difficulties = Counter(item["difficulty"] for item in trivia)
    assert len(difficulties) >= 3, f"dificultad sin variación: {dict(difficulties)}"

    long_answers = [
        item for item in trivia if len(item["canonical_answer"].split()) >= 3
    ]
    without_alias = [item for item in long_answers if not item["aliases"]]
    ratio = len(without_alias) / max(len(long_answers), 1)
    assert ratio <= 0.35, (
        f"{len(without_alias)}/{len(long_answers)} respuestas largas sin alias"
    )

    answers = Counter(item["canonical_answer"].casefold() for item in trivia)
    dominant = [answer for answer, count in answers.items() if count > 5]
    assert dominant == [], f"respuestas sobrerrepresentadas: {dominant[:5]}"


def test_competitive_import_endpoint_is_idempotent(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = json.loads(CORPUS.read_text(encoding="utf-8"))
    small_corpus = tmp_path / "competitive.json"
    small_corpus.write_text(
        json.dumps({"items": source["items"][:3]}, ensure_ascii=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        transfer.get_settings(), "competitive_knowledge_file", small_corpus
    )
    first = client.post("/api/import/competitive")
    second = client.post("/api/import/competitive")
    assert first.status_code == 200
    assert first.json() == {"created": 3, "skipped": 0, "errors": []}
    assert second.json() == {"created": 0, "skipped": 3, "errors": []}
