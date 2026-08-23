from __future__ import annotations

import argparse
import base64
import json
import time
import unicodedata
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / ".tmp" / "open_trivia_es.json"
API_ROOT = "https://opentdb.com"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
USER_AGENT = "cultura-local/1.2.0 competitive-corpus-builder"

CATEGORIES = {
    9: ("cultura_general", "conocimiento_general"),
    10: ("literatura", "libros"),
    17: ("ciencia", "ciencias_naturales"),
    18: ("tecnologia", "informatica"),
    19: ("ciencia", "matematicas"),
    20: ("mitologia", "mitologia"),
    21: ("deportes", "deportes"),
    22: ("geografia", "geografia"),
    23: ("historia", "historia"),
    24: ("historia", "politica"),
    25: ("arte", "arte"),
    27: ("ciencia", "animales"),
}
REJECTED_QUESTION_PATTERNS = (
    "which of",
    "which one",
    "of these",
    "the following",
    "all of",
    "except for",
    "is not ",
    "was not ",
    "are not ",
    "were not ",
    "magic: the gathering",
    "harry potter",
    "malazan",
    "username evie",
)


def _decode(value: str) -> str:
    return base64.b64decode(value).decode("utf-8")


def _normalized(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(
        "".join(
            character
            for character in decomposed
            if not unicodedata.combining(character)
        )
        .replace("¿", "")
        .replace("?", "")
        .split()
    )


def fetch_questions(per_category: int) -> list[dict[str, Any]]:
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(headers=headers, follow_redirects=True, timeout=30) as client:
        token_response = client.get(
            f"{API_ROOT}/api_token.php", params={"command": "request"}
        )
        token_response.raise_for_status()
        token = token_response.json()["token"]
        time.sleep(5.2)
        questions: list[dict[str, Any]] = []
        for position, (category_id, taxonomy) in enumerate(CATEGORIES.items()):
            if position:
                time.sleep(5.2)
            params = {
                "amount": min(50, per_category),
                "category": category_id,
                "type": "multiple",
                "encode": "base64",
                "token": token,
            }
            response = client.get(f"{API_ROOT}/api.php", params=params)
            if response.status_code == 429:
                time.sleep(6)
                response = client.get(f"{API_ROOT}/api.php", params=params)
            response.raise_for_status()
            body = response.json()
            if body.get("response_code") != 0:
                continue
            for raw in body["results"]:
                question = _decode(raw["question"]).strip()
                answer = _decode(raw["correct_answer"]).strip()
                incorrect = [_decode(value).strip() for value in raw["incorrect_answers"]]
                if not question or not answer or len(question) > 360 or len(answer) > 120:
                    continue
                if any(
                    pattern in question.casefold()
                    for pattern in REJECTED_QUESTION_PATTERNS
                ):
                    continue
                questions.append(
                    {
                        "id": f"opentdb-{category_id}-{len(questions) + 1}",
                        "question_en": question,
                        "answer_en": answer,
                        "incorrect_en": incorrect,
                        "difficulty": raw["difficulty"],
                        "category": taxonomy[0],
                        "subcategory": taxonomy[1],
                    }
                )
    return questions


def _schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "keep": {"type": "boolean"},
                        "question_es": {"type": "string"},
                        "answer_es": {"type": "string"},
                    },
                    "required": [
                        "id",
                        "keep",
                        "question_es",
                        "answer_es",
                    ],
                },
            }
        },
        "required": ["items"],
    }


def translate_and_curate(
    raw_questions: list[dict[str, Any]], model: str, batch_size: int
) -> list[dict[str, Any]]:
    system = """
Sos editor profesional de preguntas de trivia en español neutro, con foco en
competencias de cultura general y Pasapalabra. Recibirás preguntas abiertas
en inglés, su respuesta y distractores solo como contexto.

Para cada elemento:
- Conservá el id.
- Reescribí una pregunta ABIERTA, autosuficiente y natural; nunca menciones
  "las siguientes opciones".
- Traducí títulos solo cuando exista una forma española ampliamente asentada.
- Conservá nombres propios con su grafía correcta.
- Rechazá con keep=false preguntas ambiguas, temporalmente variables,
  extremadamente de nicho, sobre detalles de franquicias, basadas en una
  trampa de opciones, o de memorización mecánica de números/tablas.
- Rechazá si no estás seguro de que la respuesta sea correcta.
Respondé exclusivamente el JSON solicitado.
""".strip()
    by_id = {item["id"]: item for item in raw_questions}
    translated: list[dict[str, Any]] = []
    with httpx.Client(timeout=45) as client:
        for start in range(0, len(raw_questions), batch_size):
            batch = raw_questions[start : start + batch_size]
            try:
                response = client.post(
                    OLLAMA_URL,
                    json={
                        "model": model,
                        "stream": False,
                        "format": _schema(),
                        "options": {"temperature": 0.1},
                        "messages": [
                            {"role": "system", "content": system},
                            {
                                "role": "user",
                                "content": json.dumps(batch, ensure_ascii=False),
                            },
                        ],
                    },
                )
                response.raise_for_status()
                content = response.json()["message"]["content"]
                parsed = json.loads(content)
                parsed_items = parsed["items"]
            except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
                print(
                    f"Omitidas {start + 1}-"
                    f"{min(start + batch_size, len(raw_questions))}: {exc}"
                )
                continue
            for item in parsed_items:
                original = by_id.get(item["id"])
                if original is None:
                    continue
                translated.append({**original, **item})
            print(
                f"Curadas {min(start + batch_size, len(raw_questions))}/"
                f"{len(raw_questions)}"
            )
    return translated


def final_filter(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    forbidden = (
        "cuál de las siguientes",
        "cual de las siguientes",
        "qué opción",
        "que opcion",
        "verdadero o falso",
        "actualmente",
        "en la actualidad",
    )
    for item in items:
        question = str(item.get("question_es", "")).strip()
        answer = str(item.get("answer_es", "")).strip()
        if not item.get("keep") or not question or not answer:
            continue
        normalized_question = _normalized(question)
        if any(value in normalized_question for value in forbidden):
            continue
        signature = (normalized_question, _normalized(answer))
        if signature in seen:
            continue
        seen.add(signature)
        result.append(item)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Descarga trivia CC BY-SA y la cura en español con Ollama local."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--per-category", type=int, default=50)
    parser.add_argument("--model", default="gemma4:e4b")
    parser.add_argument("--batch-size", type=int, default=20)
    args = parser.parse_args()
    raw = fetch_questions(args.per_category)
    print(f"Descargadas: {len(raw)}")
    translated = translate_and_curate(raw, args.model, args.batch_size)
    accepted = final_filter(translated)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {
                "source": "https://opentdb.com/",
                "license": "CC BY-SA 4.0",
                "items": accepted,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Aceptadas: {len(accepted)}")
    print(f"Archivo: {args.output}")


if __name__ == "__main__":
    main()
