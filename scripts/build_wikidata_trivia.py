"""Convierte declaraciones de Wikidata en preguntas de trivia verificables.

Cada pregunta nace de una declaración concreta (sujeto, propiedad, valor), así
que la procedencia es exacta y no hay redacción inventada. Las plantillas solo
usan propiedades estables: nada de cargos vigentes, poblaciones ni rankings, que
caducan y ensucian el repaso.

Reglas de calidad que aplica el generador:

- la declaración tiene que ser única y sin fecha de fin (nada de ex-capitales);
- el sujeto necesita etiqueta en español y notoriedad mínima;
- la respuesta no puede repetir el enunciado;
- ninguna respuesta puede dominar el corpus.
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from answer_aliases import AnswerKind, generate_aliases

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHE = PROJECT_ROOT / ".tmp" / "wikidata_cache.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "seed" / "wikidata_trivia.json"

INSTANCE_OF = "P31"
END_TIME = "P582"

HUMAN = "Q5"
PAINTINGS = {"Q3305213", "Q93184", "Q110304307"}
BOOKS = {"Q7725634", "Q8261", "Q571", "Q47461344", "Q49084", "Q25379", "Q1372064"}
FILMS = {"Q11424", "Q24869", "Q506240"}
ELEMENTS = {"Q11344"}
RIVERS = {"Q4022", "Q47521"}
MOUNTAINS = {"Q8502", "Q54050", "Q8072"}
COUNTRIES = {"Q6256", "Q3624078", "Q7275", "Q1520223"}
SETTLEMENTS = {"Q515", "Q3957", "Q5119", "Q486972", "Q1549591", "Q1093829"}
DEITIES = {"Q178885", "Q22989102", "Q11688446", "Q205985", "Q16334295", "Q193291"}

# Notoriedad mínima: un sujeto con pocos enlaces interlingüísticos es una
# pregunta de nicho, no de cultura general.
MIN_SITELINKS = 12
MAX_PER_ANSWER = 4
MAX_PER_SUBJECT = 3


CREATIVE_WORKS = PAINTINGS | BOOKS | FILMS

# Respuestas que Wikidata almacena como marcador y no enseñan nada.
JUNK_ANSWERS = {
    "desconocido", "desconocida", "unknown", "sin valor", "ninguno", "ninguna",
    "anónimo", "anonimo", "no aplica", "varios", "varias",
}


@dataclass(frozen=True)
class Template:
    """Una propiedad de Wikidata convertida en pregunta."""

    prop: str
    question: str
    category: str
    subcategory: str
    answer_kind: AnswerKind
    tag: str
    subject_classes: frozenset[str] = field(default_factory=frozenset)
    exclude_classes: frozenset[str] = field(default_factory=frozenset)
    year_only: bool = False
    # Notoriedad mínima propia. Preguntar la capital de una isla pequeña es
    # trivia legítima; preguntar el año de nacimiento de un físico que nadie
    # ubica, no. Por eso el listón no puede ser el mismo para todas.
    min_sitelinks: int = MIN_SITELINKS


TEMPLATES: tuple[Template, ...] = (
    Template("P36", "¿Cuál es la capital de {subject}?", "geografia", "capitales",
             AnswerKind.place, "capital"),
    Template("P17", "¿En qué país se encuentra {subject}?", "geografia", "paises",
             AnswerKind.place, "pais", exclude_classes=frozenset(COUNTRIES | {HUMAN})),
    Template("P30", "¿En qué continente se encuentra {subject}?", "geografia",
             "continentes", AnswerKind.place, "continente",
             subject_classes=frozenset(COUNTRIES)),
    Template("P38", "¿Cuál es la moneda oficial de {subject}?", "geografia", "economia",
             AnswerKind.other, "moneda", subject_classes=frozenset(COUNTRIES)),
    Template("P37", "¿Cuál es el idioma oficial de {subject}?", "geografia", "idiomas",
             AnswerKind.other, "idioma", subject_classes=frozenset(COUNTRIES)),
    Template("P403", "¿En qué desemboca el río {subject}?", "geografia", "rios",
             AnswerKind.place, "desembocadura", subject_classes=frozenset(RIVERS)),
    Template("P610", "¿Cuál es el punto más alto de {subject}?", "geografia", "relieve",
             AnswerKind.place, "cumbre"),
    Template("P50", "¿Quién escribió {subject}?", "literatura", "autores",
             AnswerKind.person, "autor"),
    Template("P170", "¿Quién pintó {subject}?", "arte", "pintura", AnswerKind.person,
             "pintor", subject_classes=frozenset(PAINTINGS)),
    Template("P57", "¿Quién dirigió la película {subject}?", "arte", "cine",
             AnswerKind.person, "director", subject_classes=frozenset(FILMS)),
    # En una película, P86 es quien firma la banda sonora: preguntarlo como
    # «¿quién compuso Patton?» es ambiguo.
    Template("P86", "¿Quién compuso la banda sonora de {subject}?", "arte", "cine",
             AnswerKind.person, "banda_sonora", subject_classes=frozenset(FILMS)),
    Template("P86", "¿Quién compuso {subject}?", "arte", "musica", AnswerKind.person,
             "compositor", exclude_classes=frozenset(FILMS)),
    # P135 sobre una persona devuelve corrientes que no son artísticas
    # («pacifismo»), así que la plantilla se limita a las obras.
    Template("P135", "¿A qué movimiento artístico pertenece {subject}?", "arte",
             "movimientos", AnswerKind.other, "movimiento",
             exclude_classes=frozenset({HUMAN})),
    Template("P246", "¿Cuál es el símbolo químico del {subject}?", "ciencia", "quimica",
             AnswerKind.other, "simbolo", subject_classes=frozenset(ELEMENTS)),
    Template("P61", "¿Quién descubrió {subject}?", "ciencia", "descubrimientos",
             AnswerKind.person, "descubridor", min_sitelinks=40),
    Template("P112", "¿Quién fundó {subject}?", "historia", "fundaciones",
             AnswerKind.person, "fundador", min_sitelinks=40),
    Template("P19", "¿En qué ciudad nació {subject}?", "historia", "biografias",
             AnswerKind.place, "nacimiento", subject_classes=frozenset({HUMAN}),
             min_sitelinks=75),
    Template("P569", "¿En qué año nació {subject}?", "historia", "biografias",
             AnswerKind.date, "anio_nacimiento", subject_classes=frozenset({HUMAN}),
             year_only=True, min_sitelinks=90),
    Template("P570", "¿En qué año murió {subject}?", "historia", "biografias",
             AnswerKind.date, "anio_muerte", subject_classes=frozenset({HUMAN}),
             year_only=True, min_sitelinks=90),
    # P571 sobre un cuadro es su fecha de creación: «se fundó» no aplica.
    Template("P571", "¿En qué año se fundó {subject}?", "historia", "cronologia",
             AnswerKind.date, "fundacion", year_only=True, min_sitelinks=40,
             exclude_classes=frozenset(CREATIVE_WORKS | {HUMAN})),
    Template("P22", "En la mitología, ¿quién es el padre de {subject}?", "mitologia",
             "genealogia", AnswerKind.person, "padre",
             subject_classes=frozenset(DEITIES)),
    Template("P25", "En la mitología, ¿quién es la madre de {subject}?", "mitologia",
             "genealogia", AnswerKind.person, "madre",
             subject_classes=frozenset(DEITIES)),
    Template("P641", "¿A qué deporte corresponde {subject}?", "deportes", "disciplinas",
             AnswerKind.other, "deporte"),
)
# P138 («se nombró en honor a») quedó fuera a propósito: Wikidata la usa para
# etimologías que no son preguntas (xenón → «desconocido», Dusambé → «lunes»).


def plain(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character) and character.isalnum()
    )


def classes_of(entity: dict[str, Any]) -> set[str]:
    result: set[str] = set()
    for statement in entity["claims"].get(INSTANCE_OF, []):
        value = statement["value"]
        if isinstance(value, dict) and "id" in value:
            result.add(str(value["id"]))
    return result


def single_statement(entity: dict[str, Any], prop: str) -> dict[str, Any] | None:
    """Devuelve la única declaración utilizable, o nada si hay ambigüedad."""
    statements = [s for s in entity["claims"].get(prop, []) if s["rank"] != "deprecated"]
    if not statements:
        return None
    preferred = [s for s in statements if s["rank"] == "preferred"]
    usable = preferred or statements
    if len(usable) != 1:
        return None
    statement = usable[0]
    # Una declaración con fecha de fin describe algo que dejó de ser cierto.
    if END_TIME in statement["qualifiers"]:
        return None
    return statement


def resolve_answer(
    statement: dict[str, Any], labels: dict[str, str], *, year_only: bool
) -> tuple[str, str | None] | None:
    """Convierte el valor de la declaración en texto de respuesta."""
    value = statement["value"]
    if isinstance(value, str):
        return (value, None)
    if not isinstance(value, dict):
        return None
    if "id" in value:
        qid = str(value["id"])
        label = labels.get(qid)
        if not label or label.startswith("Q"):
            return None
        return (label, qid)
    if "time" in value:
        if not year_only:
            return None
        raw = str(value["time"])
        precision = int(value.get("precision", 0))
        if precision < 9:
            return None
        sign = "-" if raw.startswith("-") else ""
        year = raw.lstrip("+-").split("-", 1)[0].lstrip("0")
        if not year:
            return None
        return (f"{sign}{year}" if not sign else f"{year} a. C.", None)
    if "text" in value:
        return (str(value["text"]), None)
    return None


def difficulty_for(sitelinks: int) -> int:
    if sitelinks >= 120:
        return 1
    if sitelinks >= 70:
        return 2
    if sitelinks >= 40:
        return 3
    if sitelinks >= 22:
        return 4
    return 5


def build_question(
    entity: dict[str, Any],
    template: Template,
    labels: dict[str, str],
    *,
    floor: int = MIN_SITELINKS,
) -> dict[str, Any] | None:
    subject = entity.get("label")
    if not subject or not isinstance(subject, str):
        return None
    if entity["sitelinks"] < max(template.min_sitelinks, floor):
        return None
    # Los anexos y desambiguaciones no son sujetos de pregunta.
    if subject.startswith(("Anexo:", "Lista de", "Categoría:")):
        return None
    subject_classes = classes_of(entity)
    if template.subject_classes and not (subject_classes & template.subject_classes):
        return None
    if template.exclude_classes and (subject_classes & template.exclude_classes):
        return None
    statement = single_statement(entity, template.prop)
    if statement is None:
        return None
    resolved = resolve_answer(statement, labels, year_only=template.year_only)
    if resolved is None:
        return None
    answer, answer_qid = resolved
    answer = answer.strip()
    if not answer or len(answer) > 60:
        return None
    if answer.casefold() in JUNK_ANSWERS:
        return None
    # Si la respuesta ya está en el enunciado, la pregunta se contesta sola.
    if plain(answer) in plain(subject) or plain(subject) in plain(answer):
        return None

    prompt = template.question.format(subject=subject)
    aliases = generate_aliases(answer, kind=template.answer_kind)
    difficulty = difficulty_for(int(entity["sitelinks"]))
    entity_id = str(entity["id"])
    source_url = f"https://www.wikidata.org/wiki/{entity_id}#{template.prop}"
    return {
        "kind": "question",
        "language": "es",
        "title": prompt.rstrip("?¿")[:240],
        "prompt": prompt,
        "canonical_answer": answer,
        "explanation": (
            f"{subject} → {answer}. Dato tomado de la declaración "
            f"{template.prop} de {entity_id} en Wikidata."
        ),
        "category": template.category,
        "subcategory": template.subcategory,
        "difficulty": difficulty,
        "status": "verified",
        "verification_level": "single_source",
        "canonical_entity_id": f"wikidata:{entity_id}:{template.prop}",
        "volatile": False,
        "aliases": [{"alias": alias, "is_preferred": False} for alias in aliases],
        "tags": ["trivia", "competicion", "wikidata", template.tag, template.subcategory],
        "sources": [
            {
                "provider": "Wikidata",
                "url": source_url,
                "title": subject,
                "external_id": entity_id,
                "license": "CC0 1.0",
                "language": "es",
                "is_primary": True,
                "verification_notes": (
                    f"Declaración {template.prop} única y sin fecha de fin. "
                    f"Respuesta: {answer_qid or 'valor literal'}. "
                    f"Notoriedad: {entity['sitelinks']} enlaces interlingüísticos."
                ),
            }
        ],
        "create_card": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera trivia factual desde Wikidata.")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--min-sitelinks", type=int, default=MIN_SITELINKS)
    args = parser.parse_args()
    if not args.cache.is_file():
        raise FileNotFoundError(
            f"{args.cache}; ejecutá primero scripts/fetch_wikidata_entities.py"
        )
    payload = json.loads(args.cache.read_text(encoding="utf-8"))
    entities: dict[str, Any] = payload["entities"]
    labels: dict[str, str] = payload["labels"]

    produced: list[dict[str, Any]] = []
    per_subject: Counter[str] = Counter()
    per_answer: Counter[str] = Counter()
    seen: set[str] = set()
    by_template: Counter[str] = Counter()

    # Ordena por notoriedad: si hay que recortar, sobreviven los sujetos que
    # cualquiera reconocería.
    ranked = sorted(entities.values(), key=lambda item: -int(item["sitelinks"]))
    for entity in ranked:
        for template in TEMPLATES:
            if per_subject[entity["id"]] >= MAX_PER_SUBJECT:
                break
            question = build_question(entity, template, labels, floor=args.min_sitelinks)
            if question is None:
                continue
            signature = plain(question["prompt"])
            answer_key = plain(question["canonical_answer"])
            if signature in seen or per_answer[answer_key] >= MAX_PER_ANSWER:
                continue
            seen.add(signature)
            per_subject[entity["id"]] += 1
            per_answer[answer_key] += 1
            by_template[template.tag] += 1
            produced.append(question)

    document = {
        "format": "cultura-local",
        "version": 1,
        "corpus": "wikidata-trivia",
        "generated_at": datetime.now(UTC).isoformat(),
        "description": (
            "Trivia factual derivada de declaraciones únicas de Wikidata, con "
            "procedencia por declaración y sin datos que caduquen."
        ),
        "counts": dict(sorted(by_template.items())),
        "items": produced,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Entidades analizadas: {len(entities)}")
    print(f"Preguntas: {len(produced)}")
    print(f"Por plantilla: {dict(by_template.most_common())}")
    print(f"Categorías: {dict(Counter(item['category'] for item in produced))}")
    print(f"Dificultad: {dict(sorted(Counter(i['difficulty'] for i in produced).items()))}")
    print(f"Archivo: {args.output}")


if __name__ == "__main__":
    main()
