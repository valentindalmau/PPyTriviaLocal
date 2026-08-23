"""Construye el corpus de entrenamiento competitivo (rosco + trivia).

El vocabulario sale del volcado de Wikcionario filtrado por `rosco_filters`:
prioriza definiciones jugables sobre volumen bruto. El cupo por letra es
adaptativo, así que una letra pobre entrega menos palabras en vez de rellenarse
con ruido.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import unicodedata
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from wordfreq import top_n_list

sys.path.insert(0, str(Path(__file__).resolve().parent))

from answer_aliases import AnswerKind, generate_aliases
from rosco_filters import (
    family_key,
    gloss_is_usable,
    is_plausible_headword,
    is_rejected,
    score_penalties,
    strip_accents,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DUMP = PROJECT_ROOT / ".tmp" / "es-extract.jsonl.gz"
DEFAULT_TRIVIA = PROJECT_ROOT / "seed" / "curated_open_trivia.json"
DEFAULT_WIKIDATA = PROJECT_ROOT / "seed" / "wikidata_trivia.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "seed" / "competitive_knowledge.json"

LETTERS = list("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ")
# Las letras escasas se sirven primero para que no se queden sin material
# cuando una palabra ya fue asignada a otra letra.
SCARCE_FIRST = list("WXKÑQYZJ") + [letter for letter in LETTERS if letter not in set("WXKÑQYZJ")]

ALLOWED_POS = {"noun", "adj", "verb", "adv"}
MIN_RANK = 1_200
# Tope de palabras que pueden compartir el mismo arranque dentro de una letra.
# Sin esto la X se llena de `ex-` y el rosco de esa letra se resuelve solo.
PREFIX_DIVERSITY_CAP = 0.22
DIVERSITY_PREFIX_LENGTH = 2


def clean_gloss(value: str) -> str:
    result = " ".join(value.replace("\n", " ").split()).strip(" ;")
    if result and result[-1] not in ".!?":
        result += "."
    return result


def _entry_words(entries: list[Any], word: str, limit: int) -> list[str]:
    """Extrae palabras relacionadas de un bloque del volcado."""
    result: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        value = entry.get("word")
        if not isinstance(value, str):
            continue
        candidate = value.strip()
        if (
            candidate
            and candidate.casefold() != word.casefold()
            and candidate not in result
            and " " not in candidate
        ):
            result.append(candidate)
        if len(result) >= limit:
            break
    return result


def _inflected_aliases(row: dict[str, Any], word: str) -> list[str]:
    """Formas que un jugador puede tipear y merecen aceptarse."""
    aliases: list[str] = []
    for form in row.get("forms") or []:
        if not isinstance(form, dict):
            continue
        tags = {str(tag) for tag in (form.get("tags") or [])}
        value = form.get("form")
        if not isinstance(value, str) or " " in value:
            continue
        if (
            tags & {"feminine", "masculine"}
            and not tags & {"plural"}
            and value.casefold() != word.casefold()
            and value not in aliases
        ):
            aliases.append(value)
    return aliases[:2]


def candidate_score(candidate: dict[str, Any]) -> tuple[int, int, int, str]:
    """Menor es mejor: penalización, luego frecuencia, luego largo de glosa."""
    penalty = int(candidate["penalty"])
    rank = int(candidate["rank"])
    gloss_distance = abs(len(candidate["definition"]) - 95)
    return (penalty, rank, gloss_distance, candidate["word"])


def load_vocabulary_candidates(dump_path: Path, *, word_limit: int) -> list[dict[str, Any]]:
    frequency_rank = {
        word.casefold(): index for index, word in enumerate(top_n_list("es", word_limit), start=1)
    }
    best_by_word: dict[str, dict[str, Any]] = {}
    with gzip.open(dump_path, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("lang_code") != "es" or row.get("pos") not in ALLOWED_POS:
                continue
            word = str(row.get("word", "")).strip()
            if not is_plausible_headword(word):
                continue
            rank = frequency_rank.get(word.casefold())
            if rank is None or rank < MIN_RANK:
                continue
            for sense in row.get("senses", []):
                if is_rejected(row, sense):
                    continue
                glosses = [str(value) for value in (sense.get("glosses") or [])]
                gloss = next(
                    (
                        cleaned
                        for cleaned in (clean_gloss(value) for value in glosses)
                        if gloss_is_usable(word, cleaned)
                    ),
                    "",
                )
                if not gloss:
                    continue
                penalty = score_penalties(row, sense)
                candidate = {
                    "word": word,
                    "rank": rank,
                    "pos": row["pos"],
                    "definition": gloss,
                    "penalty": penalty.points,
                    "penalty_reasons": penalty.reasons,
                    "synonyms": _entry_words(row.get("synonyms") or [], word, 6),
                    "antonyms": _entry_words(row.get("antonyms") or [], word, 4),
                    "related": _entry_words(row.get("related") or [], word, 4),
                    "aliases": _inflected_aliases(row, word),
                }
                key = word.casefold()
                previous = best_by_word.get(key)
                if previous is None or candidate_score(candidate) < candidate_score(previous):
                    best_by_word[key] = candidate
                break
    return list(best_by_word.values())


def deduplicate_families(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Una sola palabra por familia derivativa: la mejor puntuada."""
    by_family: dict[str, dict[str, Any]] = {}
    for candidate in sorted(candidates, key=candidate_score):
        key = family_key(candidate["word"])
        if key not in by_family:
            by_family[key] = candidate
    return list(by_family.values())


def assign_letters(
    candidates: list[dict[str, Any]], *, maximum: int, minimum: int
) -> list[dict[str, Any]]:
    assigned: list[dict[str, Any]] = []
    used: set[str] = set()
    for letter in SCARCE_FIRST:
        needle = strip_accents(letter)
        available = [
            candidate for candidate in candidates if candidate["word"].casefold() not in used
        ]
        starts = [
            candidate
            for candidate in available
            if strip_accents(candidate["word"]).startswith(needle)
        ]
        contains = [
            candidate
            for candidate in available
            if needle in strip_accents(candidate["word"])
            and not strip_accents(candidate["word"]).startswith(needle)
        ]
        starts.sort(key=candidate_score)
        contains.sort(key=candidate_score)
        # Para letras con poco material inicial, `contiene` es la regla legítima
        # del rosco y completa la letra sin bajar el listón.
        pool = starts + contains
        cap = max(2, int(maximum * PREFIX_DIVERSITY_CAP))
        prefix_counts: Counter[str] = Counter()
        selected: list[dict[str, Any]] = []
        for candidate in pool:
            if len(selected) >= maximum:
                break
            plain = strip_accents(candidate["word"])
            prefix = plain[:DIVERSITY_PREFIX_LENGTH]
            if prefix_counts[prefix] >= cap:
                continue
            prefix_counts[prefix] += 1
            selected.append(candidate)
        if len(selected) < minimum:
            raise RuntimeError(
                f"La letra {letter} solo reúne {len(selected)} palabras jugables "
                f"(mínimo {minimum}). Revisá los filtros o bajá --min-per-letter."
            )
        for candidate in selected:
            used.add(candidate["word"].casefold())
            plain = strip_accents(candidate["word"])
            assigned.append(
                {
                    **candidate,
                    "letter": letter,
                    "letter_rule": "starts_with" if plain.startswith(needle) else "contains",
                }
            )
    return assigned


def difficulty_for_rank(rank: int) -> int:
    if rank <= 4_000:
        return 1
    if rank <= 9_000:
        return 2
    if rank <= 20_000:
        return 3
    if rank <= 45_000:
        return 4
    return 5


def vocabulary_item(candidate: dict[str, Any]) -> dict[str, Any]:
    word = candidate["word"]
    letter = candidate["letter"]
    starts = candidate["letter_rule"] == "starts_with"
    rule = f"Empieza por {letter}" if starts else f"Contiene la {letter}"
    prompt = f"{rule}: {candidate['definition']}"
    source_url = f"https://es.wiktionary.org/wiki/{quote(word.replace(' ', '_'))}"
    tier = difficulty_for_rank(int(candidate["rank"]))
    aliases = [{"alias": alias, "is_preferred": False} for alias in candidate["aliases"]]
    return {
        "kind": "vocabulary",
        "language": "es",
        "title": f"Rosco · {word}",
        "prompt": prompt,
        "canonical_answer": word,
        "explanation": candidate["definition"],
        "category": "vocabulario",
        "subcategory": "lexico_competitivo",
        "difficulty": tier,
        "status": "verified",
        "verification_level": "single_source",
        "canonical_entity_id": f"wikcionario:es:{word.casefold()}",
        "volatile": False,
        "aliases": aliases,
        "tags": [
            "pasapalabra",
            "rosco",
            "vocabulario",
            f"letra_{letter.casefold()}",
            candidate["letter_rule"],
            f"frecuencia_{tier}",
        ],
        "sources": [
            {
                "provider": "Wikcionario",
                "url": source_url,
                "title": word,
                "license": "CC BY-SA 4.0",
                "language": "es",
                "is_primary": True,
                "verification_notes": (
                    "Definición extraída del volcado estructurado de Wikcionario "
                    "mediante Wiktextract/Kaikki; selección por frecuencia wordfreq "
                    "y filtros de jugabilidad (sin filtración de raíz ni anáforas)."
                ),
            }
        ],
        "vocabulary": {
            "word": word,
            "part_of_speech": candidate["pos"],
            "definition": candidate["definition"],
            "secondary_meanings": [],
            "synonyms": candidate["synonyms"],
            "antonyms": candidate["antonyms"],
            "confusable_words": candidate["related"],
            "semantic_family": [],
            "rosco_hint": prompt,
            "starts_with_letter": letter if starts else None,
            "contains_letter": None if starts else letter,
        },
        "create_card": True,
    }


# Marcas del enunciado que revelan qué tipo de respuesta se espera. Las
# preguntas de Open Trivia DB no traen tipado estructural como Wikidata, así que
# el tipo se deduce de cómo está formulada la pregunta, no de la respuesta.
_PERSON_CUES = (
    "quién", "quien", "qué escultor", "qué pintor", "qué artista",
    "qué arquitecto", "qué escritor", "qué director", "qué autor",
    "qué compositor", "qué científico", "qué físico", "qué filósofo",
)
_DATE_CUES = ("en qué fecha", "en qué año", "en qué siglo")
_PLACE_CUES = (
    "en qué país", "en qué ciudad", "en qué continente", "cuál es la capital",
    "en qué isla", "dónde", "donde",
)
_WORK_CUES = ("qué novela", "qué libro", "qué película", "qué obra", "qué cuadro")


def answer_kind_for(question: str) -> AnswerKind:
    lowered = question.casefold()
    if any(cue in lowered for cue in _DATE_CUES):
        return AnswerKind.date
    if any(cue in lowered for cue in _PERSON_CUES):
        return AnswerKind.person
    if any(cue in lowered for cue in _PLACE_CUES):
        return AnswerKind.place
    if any(cue in lowered for cue in _WORK_CUES):
        return AnswerKind.work
    return AnswerKind.other


def opentdb_item(raw: dict[str, Any]) -> dict[str, Any]:
    difficulty = {"easy": 2, "medium": 3, "hard": 4}.get(str(raw.get("difficulty")), 3)
    answer = str(raw["answer_es"]).strip()
    question = str(raw["question_es"]).strip()
    aliases = generate_aliases(
        answer,
        kind=answer_kind_for(question),
        extra=list(raw.get("aliases", [])),
    )
    return {
        "kind": "question",
        "language": "es",
        "title": question.rstrip("?¿")[:240],
        "prompt": question,
        "canonical_answer": answer,
        "explanation": f"Respuesta correcta: {answer}.",
        "category": raw["category"],
        "subcategory": raw["subcategory"],
        "difficulty": difficulty,
        "status": "verified",
        "verification_level": "single_source",
        "canonical_entity_id": raw["id"],
        "volatile": False,
        "aliases": [{"alias": alias, "is_preferred": False} for alias in aliases],
        "tags": ["trivia", "competicion", "opentdb", raw["subcategory"]],
        "sources": [
            {
                "provider": "Open Trivia DB",
                "url": "https://opentdb.com/",
                "title": "Open Trivia Database",
                "external_id": raw["id"],
                "license": "CC BY-SA 4.0",
                "language": "en",
                "is_primary": True,
                "verification_notes": (
                    f"Original en inglés: {raw['question_en']} "
                    "Pregunta abierta traducida y filtrada localmente; se rechazaron "
                    "ítems ambiguos, volátiles, de franquicias o memorización mecánica."
                ),
            }
        ],
        "create_card": True,
    }


def normalized_signature(item: dict[str, Any]) -> tuple[str, str]:
    def plain(value: str) -> str:
        decomposed = unicodedata.normalize("NFKD", value.casefold())
        return "".join(
            character
            for character in decomposed
            if not unicodedata.combining(character) and character.isalnum()
        )

    return (plain(item["prompt"]), plain(item["canonical_answer"]))


def deduplicate_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Evita preguntas repetidas y respuestas sobrerrepresentadas."""
    seen: set[tuple[str, str]] = set()
    answer_counts: Counter[str] = Counter()
    result: list[dict[str, Any]] = []
    for item in items:
        signature = normalized_signature(item)
        if signature in seen:
            continue
        answer = signature[1]
        if item["kind"] == "question" and answer_counts[answer] >= 3:
            continue
        seen.add(signature)
        answer_counts[answer] += 1
        result.append(item)
    return result


def load_trivia(opentdb: Path, wikidata: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if opentdb.is_file():
        document = json.loads(opentdb.read_text(encoding="utf-8"))
        items.extend(opentdb_item(entry) for entry in document["items"])
    if wikidata.is_file():
        document = json.loads(wikidata.read_text(encoding="utf-8"))
        items.extend(document["items"])
    return items


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Construye el corpus de entrenamiento competitivo."
    )
    parser.add_argument("--wiktionary-dump", type=Path, default=DEFAULT_DUMP)
    parser.add_argument("--trivia", type=Path, default=DEFAULT_TRIVIA)
    parser.add_argument("--wikidata-trivia", type=Path, default=DEFAULT_WIKIDATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-per-letter", type=int, default=70)
    parser.add_argument("--min-per-letter", type=int, default=12)
    parser.add_argument("--word-limit", type=int, default=120_000)
    args = parser.parse_args()
    if not args.wiktionary_dump.is_file():
        raise FileNotFoundError(args.wiktionary_dump)

    raw = load_vocabulary_candidates(args.wiktionary_dump, word_limit=args.word_limit)
    families = deduplicate_families(raw)
    vocabulary = assign_letters(
        families, maximum=args.max_per_letter, minimum=args.min_per_letter
    )
    trivia = load_trivia(args.trivia, args.wikidata_trivia)
    items = deduplicate_items([vocabulary_item(entry) for entry in vocabulary] + trivia)
    counts = Counter(item["category"] for item in items)
    letters = Counter(
        item["vocabulary"]["starts_with_letter"] or item["vocabulary"]["contains_letter"]
        for item in items
        if item["kind"] == "vocabulary"
    )
    document = {
        "format": "cultura-local",
        "version": 3,
        "corpus": "academia-competitiva",
        "generated_at": datetime.now(UTC).isoformat(),
        "description": (
            "Corpus de alto rendimiento para Rosco y trivia: vocabulario jugable "
            "por letra y preguntas factuales con procedencia estructurada."
        ),
        "selection_policy": {
            "vocabulary": (
                "Wikcionario español cruzado con frecuencia wordfreq. Se rechazan "
                "definiciones que filtran la raíz de la respuesta, anáforas sin "
                "antecedente, remisiones a otra entrada, acepciones secundarias sin "
                "contexto y formas flexionadas. Una sola palabra por familia "
                "derivativa y cupo por letra adaptativo con tope de diversidad de "
                "prefijo."
            ),
            "trivia": (
                "Hechos estructurados de Wikidata con procedencia por declaración, "
                "más preguntas de Open Trivia DB traducidas y revisadas una a una."
            ),
        },
        "counts": dict(sorted(counts.items())),
        "letters": dict(sorted(letters.items())),
        "items": items,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    trivia_total = sum(1 for item in items if item["kind"] == "question")
    vocabulary_total = sum(1 for item in items if item["kind"] == "vocabulary")
    print(f"Candidatos crudos: {len(raw)}")
    print(f"Tras dedup por familia: {len(families)}")
    print(f"Vocabulario: {vocabulary_total}")
    print(f"Trivia: {trivia_total}")
    print(f"Total: {len(items)}")
    print(f"Letras: {dict(sorted(letters.items()))}")
    print(f"Archivo: {args.output}")


if __name__ == "__main__":
    main()
