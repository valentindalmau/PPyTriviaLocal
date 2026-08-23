"""Audita el corpus competitivo empaquetado.

Además de la coherencia estructural, verifica las propiedades que hacen que una
pregunta sea jugable: que la definición no filtre la respuesta, que no dependa
de un antecedente ausente, que no se repitan familias derivativas y que ninguna
respuesta domine el corpus.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from backend.app.services.normalization import normalize_answer
from backend.app.settings import get_settings

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rosco_filters import (
    family_key,
    has_dangling_reference,
    leaks_answer,
)

ALPHABET = set("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ")
FORBIDDEN_PATTERNS = (
    "número atómico",
    "numero atomico",
    "elemento número",
    "elemento numero",
    "cuál de las siguientes",
    "cual de las siguientes",
)
MAX_ANSWER_SHARE = 5
MIN_TRIVIA_ALIAS_RATIO = 0.25


def rosco_normalize(value: str) -> str:
    protected = value.casefold().replace("ñ", "\x01")
    return normalize_answer(protected, remove_accents=True).replace("\x01", "ñ")


def main() -> None:
    path = get_settings().competitive_knowledge_file
    payload = json.loads(path.read_text(encoding="utf-8"))
    items = payload["items"]
    signatures: set[tuple[str, str]] = set()
    errors: list[str] = []
    warnings: list[str] = []
    letters: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    families: Counter[str] = Counter()
    answers: Counter[str] = Counter()
    difficulties: Counter[int] = Counter()
    leaking = 0
    dangling = 0
    with_aliases = 0

    for index, item in enumerate(items, start=1):
        prompt = item["prompt"].casefold()
        answer = item["canonical_answer"]
        signature = (normalize_answer(prompt), normalize_answer(answer))
        if signature in signatures:
            errors.append(f"{index}: duplicado exacto")
        signatures.add(signature)
        if not item.get("sources"):
            errors.append(f"{index}: sin fuente")
        # La veda apunta a las preguntas de memorización mecánica («¿qué
        # elemento tiene número atómico 74?»), no a una definición de rosco que
        # menciona el dato al describir el elemento.
        if item["kind"] == "question" and any(
            pattern in prompt for pattern in FORBIDDEN_PATTERNS
        ):
            errors.append(f"{index}: patrón de bajo valor")
        if answer.casefold() in {"none", "null", "desconocido"}:
            errors.append(f"{index}: respuesta vacía o desconocida")
        categories[item["category"]] += 1
        difficulties[int(item["difficulty"])] += 1
        answers[normalize_answer(answer, remove_accents=True)] += 1
        if item.get("aliases"):
            with_aliases += 1

        vocabulary = item.get("vocabulary")
        if not vocabulary:
            continue
        word = vocabulary["word"]
        definition = vocabulary["definition"]
        if leaks_answer(word, definition):
            leaking += 1
            errors.append(f"{index}: la definición de «{word}» filtra la respuesta")
        if has_dangling_reference(definition):
            dangling += 1
            errors.append(f"{index}: «{word}» depende de un antecedente ausente")
        families[family_key(word)] += 1
        starts_with = vocabulary.get("starts_with_letter")
        contains = vocabulary.get("contains_letter")
        letter = starts_with or contains
        if letter:
            letters[letter.upper()] += 1
            normalized_letter = rosco_normalize(letter)
            normalized_word = rosco_normalize(answer)
            if starts_with and not normalized_word.startswith(normalized_letter):
                errors.append(f"{index}: la respuesta no empieza por {letter}")
            if contains and normalized_letter not in normalized_word:
                errors.append(f"{index}: la respuesta no contiene {letter}")

    repeated_families = {key: count for key, count in families.items() if count > 1}
    for key, count in sorted(repeated_families.items())[:10]:
        errors.append(f"familia derivativa repetida «{key}» ({count} palabras)")
    for answer, count in answers.most_common():
        if count > MAX_ANSWER_SHARE:
            warnings.append(f"la respuesta «{answer}» aparece {count} veces")

    missing = ALPHABET - set(letters)
    if missing:
        errors.append(f"Letras sin vocabulario: {sorted(missing)}")

    trivia = [item for item in items if item["kind"] == "question"]
    trivia_with_aliases = sum(1 for item in trivia if item.get("aliases"))
    if trivia and trivia_with_aliases / len(trivia) < MIN_TRIVIA_ALIAS_RATIO:
        warnings.append(
            f"solo {trivia_with_aliases}/{len(trivia)} preguntas tienen alias; "
            "escribir la respuesta completa va a generar falsos errores"
        )
    if len(difficulties) < 3:
        warnings.append(f"la dificultad casi no varía: {dict(difficulties)}")

    vocabulary_total = sum(1 for item in items if item["kind"] == "vocabulary")
    print(f"Conocimientos: {len(items)}")
    print(f"  vocabulario: {vocabulary_total}   trivia: {len(trivia)}")
    print(f"Categorías: {dict(sorted(categories.items()))}")
    print(f"Letras: {dict(sorted(letters.items()))}")
    print(f"Dificultad: {dict(sorted(difficulties.items()))}")
    print(f"Con alias: {with_aliases} ({100 * with_aliases / max(len(items), 1):.1f}%)")
    print("Calidad del rosco:")
    print(f"  definiciones que filtran la respuesta: {leaking}")
    print(f"  definiciones con antecedente ausente:  {dangling}")
    print(f"  familias derivativas repetidas:        {len(repeated_families)}")
    print(f"Avisos: {len(warnings)}")
    for warning in warnings[:15]:
        print(f"  ~ {warning}")
    print(f"Errores: {len(errors)}")
    for error in errors[:40]:
        print(f"  x {error}")
    if errors:
        raise RuntimeError("La auditoría competitiva encontró errores.")


if __name__ == "__main__":
    main()
