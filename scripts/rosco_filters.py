"""Filtros de calidad para el vocabulario del rosco.

Reglas que decide este módulo, en orden de importancia:

1. La definición nunca puede contener la raíz de la respuesta.
2. La definición tiene que sostenerse sola, sin anáforas colgantes.
3. Una sola palabra por familia derivativa.
4. Las acepciones principales valen más que las secundarias.
5. Los préstamos sin adaptar y los regionalismos penalizan, no eliminan.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

STEM_PREFIX = 4
FAMILY_PREFIX = 5

# Sufijos derivativos ordenados de más largo a más corto. Se recortan una sola
# vez para obtener una raíz aproximada; no pretende ser un lematizador real.
SUFFIXES = (
    "aciones", "iciones", "amientos", "imientos", "amiento", "imiento",
    "adores", "adoras", "idades", "edades", "ancias", "encias", "ismos",
    "istas", "ación", "ición", "adora", "ables", "ibles", "anzas", "mente",
    "ador", "idad", "edad", "ancia", "encia", "ismo", "ista", "able", "ible",
    "anza", "ante", "ente", "ivo", "iva", "oso", "osa", "ero", "era", "eza",
    "ura", "aje", "ado", "ada", "ido", "ida", "ar", "er", "ir", "es", "s",
)

DANGLING_PATTERNS = (
    r"\b(?:de|a|en|con|por|para|sobre|entre|hacia)\s+"
    r"(?:este|esta|estos|estas|ese|esa|esos|esas|aquel|aquella|dicho|dicha|"
    r"dichos|dichas|él|ella|ellos|ellas)\b",
    r"^dicho\s+de\b",
    r"^se\s+dice\b",
    r"\bdel?\s+mism[oa]\s+(?:nombre|género|tipo|modo)\b",
    r"\b(?:este|esta|dicho|dicha|esa|ese)\s+"
    r"(?:animal|planta|región|lengua|idioma|país|ciudad|persona|instrumento|"
    r"árbol|fruto|ave|pez|mineral|material|deporte|juego|baile|danza)\b",
    r"^(?:de|del)\s+(?:él|ella|ellos|ellas)\b",
    r"\brelativ[oa]\s+a\s+(?:este|esta|ese|esa|dicho|dicha)\b",
    r"\bcomo\s+(?:el|la|los|las)\s+anterior\b",
    r"\bvéase\b",
    r"\bcita\s+requerida\b",
    r"\bsin\s+identificar\b",
)
_DANGLING = tuple(re.compile(pattern, re.IGNORECASE) for pattern in DANGLING_PATTERNS)

# Glosas que remiten a otra entrada en vez de definir.
REFERRAL_PATTERNS = (
    "grafía alternativa", "grafia alternativa", "variante de", "forma de",
    "sinónimo de", "sinonimo de", "lo mismo que", "igual que", "úsase como",
    "usase como", "apócope de", "apocope de", "acrónimo de", "acronimo de",
    "abreviatura de", "sigla de", "participio de", "plural de", "femenino de",
    "masculino de", "diminutivo de", "aumentativo de", "despectivo de",
    "conjugación de", "conjugacion de", "forma flexiva",
)

REJECTED_SENSE_TAGS = {
    "derogatory", "offensive", "vulgar", "obsolete", "archaic", "rare",
    "dated", "slur", "misspelling", "alt-of", "form-of", "obscene",
}
REJECTED_CATEGORIES = {
    "es:grafías alternativas", "es:términos despectivos",
    "es:términos malsonantes", "es:términos obsoletos",
    "es:términos vulgares", "es:términos ofensivos",
}

# Señales que restan puntos sin descartar: valen cuando no hay alternativa,
# como pasa con la W y la K.
PENALTY_CATEGORIES = {
    "es:préstamos no adaptados": 40,
    "es:palabras provenientes del inglés": 18,
    "es:palabras de origen epónimo": 30,
    "es:palabras de origen incierto": 12,
    "es:palabras de etimología sin precisar": 12,
}
PENALTY_SENSE_TAGS = {
    "neologism": 14,
    "colloquial": 8,
    "slang": 16,
    "informal": 8,
    "childish": 10,
}
REGIONAL_TAGS = {
    "Spain", "Argentina", "Mexico", "Chile", "Colombia", "Peru", "Venezuela",
    "Cuba", "Uruguay", "Bolivia", "Ecuador", "Guatemala", "Honduras",
    "Nicaragua", "Panama", "Paraguay", "Costa Rica", "El Salvador",
    "Dominican Republic", "Puerto Rico",
}

MIN_GLOSS_LENGTH = 34
MAX_GLOSS_LENGTH = 210
MIN_GLOSS_WORDS = 5


_NTILDE = ""


def strip_accents(value: str) -> str:
    """Normaliza a minúsculas sin tildes, preservando la eñe."""
    guarded = value.casefold().replace("ñ", _NTILDE)
    decomposed = unicodedata.normalize("NFKD", guarded)
    plain = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
        and (character.isalnum() or character == _NTILDE)
    )
    return plain.replace(_NTILDE, "ñ")


def stem(value: str) -> str:
    """Raíz aproximada: quita un sufijo derivativo y recorta."""
    plain = strip_accents(value)
    for suffix in SUFFIXES:
        if len(plain) - len(suffix) >= STEM_PREFIX and plain.endswith(suffix):
            plain = plain[: -len(suffix)]
            break
    return plain


def family_key(word: str) -> str:
    """Clave de familia derivativa: dos palabras con la misma clave compiten."""
    root = stem(word)
    return root[:FAMILY_PREFIX] if len(root) >= FAMILY_PREFIX else root


_TOKEN = re.compile(r"[a-záéíóúüñA-ZÁÉÍÓÚÜÑ]+")


def leaks_answer(word: str, gloss: str) -> bool:
    """True si la definición deja ver la raíz de la respuesta."""
    root = stem(word)
    if len(root) < STEM_PREFIX:
        root = strip_accents(word)
    needle = root[:STEM_PREFIX]
    if len(needle) < STEM_PREFIX:
        return strip_accents(word) in strip_accents(gloss)
    for token in _TOKEN.findall(gloss):
        plain = strip_accents(token)
        if len(plain) < STEM_PREFIX:
            continue
        if plain.startswith(needle) or stem(token)[:STEM_PREFIX] == needle:
            return True
    return False


def has_dangling_reference(gloss: str) -> bool:
    """True si la definición depende de un antecedente que el jugador no ve."""
    return any(pattern.search(gloss) for pattern in _DANGLING)


def is_referral(gloss: str) -> bool:
    """True si la glosa remite a otra entrada en vez de definir."""
    lowered = gloss.casefold()
    return any(pattern in lowered for pattern in REFERRAL_PATTERNS)


def gloss_is_usable(word: str, gloss: str) -> bool:
    """Puerta única de calidad para una definición de rosco."""
    if not (MIN_GLOSS_LENGTH <= len(gloss) <= MAX_GLOSS_LENGTH):
        return False
    if len(gloss.split()) < MIN_GLOSS_WORDS:
        return False
    if is_referral(gloss) or has_dangling_reference(gloss):
        return False
    if leaks_answer(word, gloss):
        return False
    # Una glosa que arranca con paréntesis taxonómico se lee mal en el rosco.
    return not gloss.lstrip().startswith("(")


def _names(entries: list[Any]) -> set[str]:
    result: set[str] = set()
    for entry in entries:
        if isinstance(entry, str):
            result.add(entry.casefold())
        elif isinstance(entry, dict):
            name = entry.get("name")
            if isinstance(name, str):
                result.add(name.casefold())
    return result


@dataclass
class Penalty:
    """Resultado del análisis de señales blandas de una entrada."""

    points: int = 0
    reasons: list[str] = field(default_factory=list)

    def add(self, points: int, reason: str) -> None:
        self.points += points
        self.reasons.append(reason)


def score_penalties(row: dict[str, Any], sense: dict[str, Any]) -> Penalty:
    """Suma penalizaciones blandas (no descartan, ordenan)."""
    penalty = Penalty()
    categories = _names(row.get("categories") or []) | _names(
        sense.get("categories") or []
    )
    for category, points in PENALTY_CATEGORIES.items():
        if category in categories:
            penalty.add(points, category)
    tags = {str(tag) for tag in (sense.get("tags") or [])}
    for tag, points in PENALTY_SENSE_TAGS.items():
        if tag in tags:
            penalty.add(points, tag)
    if tags & REGIONAL_TAGS:
        penalty.add(10, "regionalismo")
    index = str(sense.get("sense_index") or "")
    if index and not index.startswith("1"):
        penalty.add(22, f"acepción {index}")
    return penalty


def is_rejected(row: dict[str, Any], sense: dict[str, Any]) -> bool:
    """Descartes duros: nada de esto entra al rosco bajo ninguna circunstancia."""
    if sense.get("form_of") or sense.get("alt_of"):
        return True
    tags = {str(tag).casefold() for tag in (sense.get("tags") or [])}
    tags |= {str(tag).casefold() for tag in (row.get("tags") or [])}
    if tags & REJECTED_SENSE_TAGS:
        return True
    categories = _names(row.get("categories") or []) | _names(
        sense.get("categories") or []
    )
    return bool(categories & REJECTED_CATEGORIES)


def is_plausible_headword(word: str) -> bool:
    """Descarta nombres propios, siglas y multipalabra."""
    if not word or " " in word or "-" in word:
        return False
    if word[0].isupper() or word.isupper():
        return False
    return bool(re.fullmatch(r"[a-záéíóúüñ]{4,18}", word))
