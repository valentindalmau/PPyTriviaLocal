"""Genera respuestas alternativas aceptables para una respuesta canónica.

El corpus anterior no traía ni un alias, así que escribir `Bartholdi` en vez de
`Frédéric Auguste Bartholdi` contaba como error.

El tipo de entidad no se adivina: se recibe. Wikidata ya sabe si la respuesta es
una persona (P31=Q5) o un lugar, y adivinarlo produce alias peligrosos como
`Guerra Civil Española` → `Española`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

# Partículas que acompañan al apellido y suelen escribirse o no.
PARTICLES = {
    "de", "del", "la", "las", "le", "van", "von", "der", "den", "da", "dos",
    "di", "do", "du", "el", "al", "bin", "ibn", "mac", "mc",
}
# Palabras que encabezan un topónimo y el jugador casi nunca escribe.
GEO_PREFIXES = {
    "río", "rio", "monte", "cerro", "isla", "islas", "mar", "lago", "golfo",
    "bahía", "bahia", "cabo", "sierra", "cordillera", "volcán", "volcan",
    "desierto", "península", "peninsula", "estrecho", "canal", "pico",
    "macizo", "meseta", "llanura", "montaña", "montana", "nevado", "laguna",
}
# Artículos iniciales de títulos de obra: "El nombre de la rosa" → "nombre de
# la rosa" no sirve, pero sí conviene aceptar el título sin artículo cuando el
# jugador lo omite.
TITLE_ARTICLES = {"el", "la", "los", "las", "un", "una", "lo"}
MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}
NUMBER_WORDS = {
    "cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11,
    "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciséis": 16,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
    "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100,
    "ciento": 100, "mil": 1000,
}


@dataclass(frozen=True)
class LeadingWords:
    """Palabras iniciales que el jugador suele omitir al responder."""

    words: frozenset[str]
    minimum_words: int


MIN_ALIAS_LENGTH = 3
_PARENTHETICAL = re.compile(r"\s*\([^)]*\)\s*$")
_DATE = re.compile(r"^(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(-?\d{1,4})$", re.IGNORECASE)
_YEAR = re.compile(r"^\s*(-?\d{3,4})\s*$")
# Una respuesta con conjunción enumera dos cosas; aceptar una sola es aceptar
# media respuesta.
_CONJUNCTION = re.compile(r"\s+(?:y|e|o|u)\s+", re.IGNORECASE)


class AnswerKind(StrEnum):
    """Qué es la respuesta. Determina qué alias tienen sentido."""

    person = "person"
    place = "place"
    work = "work"
    date = "date"
    number = "number"
    other = "other"


# `Río Volga` → `Volga` con una palabra basta; un título necesita más de dos
# para que quitarle el artículo siga identificando la obra.
LEADING_WORDS: dict[AnswerKind, LeadingWords] = {
    AnswerKind.place: LeadingWords(frozenset(GEO_PREFIXES), 1),
    AnswerKind.work: LeadingWords(frozenset(TITLE_ARTICLES), 2),
}


# Los espacios duros de Wikidata rompen la comparación de respuestas.
NON_BREAKING_SPACE = chr(0xA0)


def _clean(value: str) -> str:
    return " ".join(value.replace(NON_BREAKING_SPACE, " ").split()).strip(" .,;")


def _surname_variants(value: str) -> list[str]:
    """`Vincent van Gogh` → `van Gogh`, `Gogh`."""
    words = [word for word in value.split() if word]
    if len(words) < 2:
        return []
    # Las iniciales (`R.`, `I.`) no forman parte del apellido.
    index = len(words) - 1
    while index > 0 and words[index - 1].casefold().rstrip(".") in PARTICLES:
        index -= 1
    with_particle = " ".join(words[index:])
    bare = words[-1].rstrip(".")
    variants: list[str] = []
    if len(bare) >= MIN_ALIAS_LENGTH:
        variants.append(bare)
    if with_particle.rstrip(".") != bare and len(with_particle) >= MIN_ALIAS_LENGTH:
        variants.append(with_particle)
    return variants


def _date_variants(value: str) -> list[str]:
    match = _DATE.match(value)
    if not match:
        return []
    day, month_name, year = match.groups()
    month = MONTHS.get(month_name.casefold())
    variants = [year]
    if month:
        variants.append(f"{int(day)}/{month}/{year}")
        variants.append(f"{int(day)}-{month}-{year}")
    return variants


def generate_aliases(
    answer: str,
    *,
    kind: AnswerKind = AnswerKind.other,
    extra: list[str] | None = None,
) -> list[str]:
    """Alias razonables para una respuesta canónica, sin repetirla."""
    canonical = _clean(answer)
    if not canonical:
        return []

    candidates: list[str] = [_clean(value) for value in (extra or [])]
    without_parenthetical = _clean(_PARENTHETICAL.sub("", canonical))
    if without_parenthetical != canonical:
        candidates.append(without_parenthetical)
    base = without_parenthetical or canonical
    words = base.split()

    # Una enumeración solo admite alias que la conserven entera.
    enumerated = bool(_CONJUNCTION.search(base))

    if kind is AnswerKind.person and not enumerated:
        candidates.extend(_surname_variants(base))
    elif not enumerated:
        # Cada tipo tiene su propia lista de palabras iniciales prescindibles y
        # su propio mínimo de palabras para que el alias siga siendo específico.
        leading = LEADING_WORDS.get(kind)
        if (
            leading is not None
            and len(words) > leading.minimum_words
            and words[0].casefold() in leading.words
        ):
            candidates.append(" ".join(words[1:]))

    if kind in {AnswerKind.date, AnswerKind.other}:
        candidates.extend(_date_variants(base))
    if kind in {AnswerKind.number, AnswerKind.other}:
        number = NUMBER_WORDS.get(base.casefold())
        if number is not None:
            candidates.append(str(number))
    if kind is AnswerKind.date:
        year = _YEAR.match(base)
        if year:
            candidates.append(f"año {year.group(1)}")

    seen = {canonical.casefold()}
    result: list[str] = []
    for candidate in candidates:
        cleaned = _clean(candidate)
        key = cleaned.casefold()
        if not cleaned or key in seen:
            continue
        # Los números sueltos valen aunque sean cortos; el texto necesita cuerpo.
        if not cleaned.isdigit() and len(cleaned) < MIN_ALIAS_LENGTH:
            continue
        # Nunca aceptar un alias que pierda uno de los términos enumerados.
        if enumerated and _CONJUNCTION.search(cleaned) is None:
            continue
        seen.add(key)
        result.append(cleaned)
    return result[:6]
