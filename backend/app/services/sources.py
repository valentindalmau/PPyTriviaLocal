from __future__ import annotations

import hashlib
import html
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, cast

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.app.generation_schemas import CandidateDraft, GenerationRunRequest
from backend.app.models import ItemKind, VerificationLevel
from backend.app.schemas import SourceCreate, VocabularyInput


class ExternalSourceError(RuntimeError):
    pass


class RetryableSourceError(ExternalSourceError):
    pass


class ContentSource(Protocol):
    name: str

    def fetch(self, request: GenerationRunRequest) -> list[CandidateDraft]: ...


@retry(
    retry=retry_if_exception_type((httpx.TransportError, RetryableSourceError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.25, max=2),
    reraise=True,
)
def request_json(
    client: httpx.Client,
    url: str,
    params: Mapping[str, str | int] | None = None,
) -> dict[str, object]:
    response = client.get(url, params=params)
    if response.status_code == 429 or response.status_code >= 500:
        raise RetryableSourceError(
            f"La fuente está temporalmente ocupada (HTTP {response.status_code})."
        )
    if response.status_code >= 400:
        raise ExternalSourceError(
            f"La fuente rechazó la consulta (HTTP {response.status_code})."
        )
    payload = response.json()
    if not isinstance(payload, dict):
        raise ExternalSourceError("La fuente devolvió un formato JSON inesperado.")
    return cast(dict[str, object], payload)


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return cast(dict[str, object], value)


def _objects(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [cast(dict[str, object], item) for item in value if isinstance(item, dict)]


def _text(value: object, default: str = "") -> str:
    return value if isinstance(value, str) else default


def _binding(binding: dict[str, object], name: str) -> str:
    return _text(_object(binding.get(name)).get("value"))


@dataclass(frozen=True)
class WikidataTemplate:
    query_body: str
    prompt: str
    category: str
    kind: ItemKind = ItemKind.fact
    subject_is_answer: bool = False
    prompt_subject_field: str = "subjectLabel"

    def query(self, count: int) -> str:
        return (
            "SELECT DISTINCT ?subject ?subjectLabel ?answer ?answerLabel ?termLabel WHERE {\n"
            f"{self.query_body}\n"
            'SERVICE wikibase:label { bd:serviceParam wikibase:language "es,en". }\n'
            f"}} LIMIT {count}"
        )


WIKIDATA_TEMPLATES: dict[str, WikidataTemplate] = {
    "countries_capitals": WikidataTemplate(
        "?subject wdt:P31 wd:Q6256; wdt:P36 ?answer.",
        "¿Cuál es la capital de {subject}?",
        "geografia",
        ItemKind.place,
    ),
    "authors_works": WikidataTemplate(
        "?subject wdt:P31/wdt:P279* wd:Q7725634; wdt:P50 ?answer.",
        "¿Quién escribió {subject}?",
        "literatura",
        ItemKind.work,
    ),
    "scientists_discoveries": WikidataTemplate(
        "?subject wdt:P61 ?answer. ?answer wdt:P31 wd:Q5.",
        "¿Quién descubrió o inventó {subject}?",
        "ciencia",
        ItemKind.fact,
    ),
    "people_nationalities": WikidataTemplate(
        "?subject wdt:P31 wd:Q5; wdt:P27 ?answer.",
        "¿Cuál es la nacionalidad de {subject}?",
        "cultura_general",
        ItemKind.person,
    ),
    "nobel_prizes": WikidataTemplate(
        "?subject wdt:P166 ?answer. ?answer wdt:P361 wd:Q7191.",
        "¿Qué premio Nobel recibió {subject}?",
        "ciencia",
        ItemKind.person,
    ),
    "art_movements": WikidataTemplate(
        "?subject wdt:P31 wd:Q5; wdt:P135 ?answer.",
        "¿Con qué movimiento artístico se relaciona {subject}?",
        "arte",
        ItemKind.person,
    ),
    "cities_countries": WikidataTemplate(
        "?subject wdt:P31/wdt:P279* wd:Q515; wdt:P17 ?answer.",
        "¿En qué país se encuentra {subject}?",
        "geografia",
        ItemKind.place,
    ),
    "event_dates": WikidataTemplate(
        "?subject wdt:P31/wdt:P279* wd:Q1190554; wdt:P585 ?answer.",
        "¿En qué fecha ocurrió {subject}?",
        "historia",
        ItemKind.date,
    ),
    "argentina_presidents": WikidataTemplate(
        (
            "?subject p:P39 ?statement. "
            "?statement ps:P39 wd:Q12969145; pq:P580 ?start. "
            'BIND(CONCAT("el mandato iniciado en ", STR(YEAR(?start))) AS ?termLabel) '
            "BIND(?subject AS ?answer)"
        ),
        "¿Qué persona inició {subject} como presidente de Argentina?",
        "historia_argentina",
        ItemKind.person,
        subject_is_answer=True,
        prompt_subject_field="termLabel",
    ),
}


class WikidataSource:
    name = "wikidata"
    endpoint = "https://query.wikidata.org/sparql"

    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def fetch(self, request: GenerationRunRequest) -> list[CandidateDraft]:
        template = WIKIDATA_TEMPLATES.get(request.wikidata_template)
        if template is None:
            raise ExternalSourceError("La plantilla Wikidata solicitada no existe.")
        payload = request_json(
            self.client,
            self.endpoint,
            {"query": template.query(request.spec.count), "format": "json"},
        )
        bindings = _objects(_object(payload.get("results")).get("bindings"))
        results: list[CandidateDraft] = []
        for binding in bindings:
            subject = _binding(binding, "subjectLabel")
            prompt_subject = _binding(binding, template.prompt_subject_field)
            answer = _binding(binding, "answerLabel")
            subject_uri = _binding(binding, "subject")
            answer_uri = _binding(binding, "answer")
            if template.subject_is_answer:
                answer = subject
                answer_uri = subject_uri
            if not subject or not answer or not prompt_subject:
                continue
            entity_id = answer_uri.rsplit("/", 1)[-1] if answer_uri else None
            source_id = subject_uri.rsplit("/", 1)[-1] if subject_uri else entity_id
            results.append(
                CandidateDraft(
                    kind=template.kind,
                    language=request.spec.language,
                    title=f"{prompt_subject} — {answer}",
                    prompt=template.prompt.format(subject=prompt_subject),
                    canonical_answer=answer,
                    explanation=(
                        "Relación estructurada recuperada de Wikidata: "
                        f"{subject} — {answer}."
                    ),
                    category=request.spec.categories[0]
                    if request.spec.categories
                    else template.category,
                    difficulty=request.spec.difficulty_min,
                    verification_level=VerificationLevel.single_source,
                    canonical_entity_id=entity_id,
                    sources=[
                        SourceCreate(
                            provider="Wikidata",
                            url=f"https://www.wikidata.org/wiki/{source_id}",
                            title=f"{subject} en Wikidata",
                            external_id=source_id,
                            license="CC0 1.0",
                            language=request.spec.language,
                            verification_notes=(
                                f"Plantilla SPARQL {request.wikidata_template}; "
                                "relación estructurada conservada sin reinterpretación."
                            ),
                            is_primary=True,
                        )
                    ],
                )
            )
        return results


class MediaWikiSource:
    def __init__(
        self,
        client: httpx.Client,
        *,
        wiki: str,
        name: str,
        license_name: str,
    ) -> None:
        self.client = client
        self.wiki = wiki
        self.name = name
        self.license_name = license_name

    @property
    def endpoint(self) -> str:
        return f"https://{self.wiki}/w/api.php"

    def fetch_pages(self, query: str, count: int) -> list[dict[str, object]]:
        payload = request_json(
            self.client,
            self.endpoint,
            {
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": count,
                "prop": "extracts|info",
                "exintro": 1,
                "explaintext": 1,
                "exsentences": 3,
                "inprop": "url",
                "redirects": 1,
                "format": "json",
                "formatversion": 2,
            },
        )
        return _objects(_object(payload.get("query")).get("pages"))

    def fetch(self, request: GenerationRunRequest) -> list[CandidateDraft]:
        query = request.spec.query or " ".join(request.spec.categories)
        if not query:
            raise ExternalSourceError("Indicá un tema para consultar Wikipedia.")
        results: list[CandidateDraft] = []
        for page in self.fetch_pages(query, request.spec.count):
            title = _text(page.get("title"))
            extract = " ".join(_text(page.get("extract")).split())[:700]
            url = _text(page.get("fullurl"))
            page_id = str(page.get("pageid", ""))
            if not title or not extract or not url:
                continue
            results.append(
                CandidateDraft(
                    kind=ItemKind.concept,
                    language=request.spec.language,
                    title=title,
                    prompt=f"¿Qué concepto corresponde a esta descripción? {extract[:280]}",
                    canonical_answer=title,
                    explanation=extract,
                    category=request.spec.categories[0]
                    if request.spec.categories
                    else "cultura_general",
                    difficulty=request.spec.difficulty_min,
                    verification_level=VerificationLevel.unverified,
                    canonical_entity_id=f"wikipedia:{page_id}",
                    sources=[
                        SourceCreate(
                            provider="Wikipedia",
                            url=url,
                            title=title,
                            external_id=page_id,
                            license=self.license_name,
                            language=request.spec.language,
                            verification_notes=(
                                "Resumen breve recuperado mediante MediaWiki Action API."
                            ),
                            is_primary=True,
                        )
                    ],
                )
            )
        return results


class WiktionarySource(MediaWikiSource):
    def __init__(self, client: httpx.Client) -> None:
        super().__init__(
            client,
            wiki="es.wiktionary.org",
            name="wiktionary",
            license_name="CC BY-SA 4.0",
        )

    def fetch(self, request: GenerationRunRequest) -> list[CandidateDraft]:
        query = request.spec.query or " ".join(request.spec.categories)
        if not query:
            raise ExternalSourceError("Indicá una palabra o familia léxica.")
        results: list[CandidateDraft] = []
        for page in self.fetch_pages(query, request.spec.count):
            word = _text(page.get("title"))
            extract = " ".join(_text(page.get("extract")).split())[:700]
            url = _text(page.get("fullurl"))
            page_id = str(page.get("pageid", ""))
            if not word or not extract or not url:
                continue
            results.append(
                CandidateDraft(
                    kind=ItemKind.vocabulary,
                    language=request.spec.language,
                    title=word,
                    prompt=f"¿Qué palabra corresponde a esta definición? {extract[:360]}",
                    canonical_answer=word,
                    explanation=extract,
                    category=request.spec.categories[0]
                    if request.spec.categories
                    else "vocabulario",
                    difficulty=request.spec.difficulty_min,
                    verification_level=VerificationLevel.unverified,
                    canonical_entity_id=f"wiktionary:{page_id}",
                    vocabulary=VocabularyInput(word=word, definition=extract[:500]),
                    sources=[
                        SourceCreate(
                            provider="Wiktionary",
                            url=url,
                            title=word,
                            external_id=page_id,
                            license=self.license_name,
                            language=request.spec.language,
                            verification_notes=(
                                "Extracto comunitario sin estructura uniforme; "
                                "requiere validación manual."
                            ),
                            is_primary=True,
                        )
                    ],
                )
            )
        return results


class OpenTriviaDBSource:
    name = "open_trivia_db"
    endpoint = "https://opentdb.com/api.php"

    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def fetch(self, request: GenerationRunRequest) -> list[CandidateDraft]:
        params: dict[str, str | int] = {"amount": request.spec.count}
        if request.open_trivia_category:
            params["category"] = request.open_trivia_category
        if request.open_trivia_difficulty:
            params["difficulty"] = request.open_trivia_difficulty
        if request.open_trivia_type:
            params["type"] = request.open_trivia_type
        payload = request_json(self.client, self.endpoint, params)
        code = payload.get("response_code")
        if code != 0:
            raise ExternalSourceError(
                f"Open Trivia DB no pudo devolver resultados (código {code})."
            )
        results: list[CandidateDraft] = []
        for raw in _objects(payload.get("results")):
            prompt = html.unescape(_text(raw.get("question"))).strip()
            answer = html.unescape(_text(raw.get("correct_answer"))).strip()
            category = html.unescape(_text(raw.get("category"), "trivia"))
            difficulty = {"easy": 1, "medium": 3, "hard": 5}.get(
                _text(raw.get("difficulty")), request.spec.difficulty_min
            )
            if not prompt or not answer:
                continue
            external_id = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:20]
            results.append(
                CandidateDraft(
                    kind=ItemKind.question,
                    language="en",
                    title=prompt[:240],
                    prompt=prompt,
                    canonical_answer=answer,
                    explanation="Pregunta original en inglés importada para revisión.",
                    category=request.spec.categories[0]
                    if request.spec.categories
                    else category.casefold().replace(" ", "_"),
                    difficulty=difficulty,
                    verification_level=VerificationLevel.unverified,
                    sources=[
                        SourceCreate(
                            provider="Open Trivia DB",
                            url="https://opentdb.com/",
                            title="Open Trivia Database",
                            external_id=external_id,
                            license="CC BY-SA 4.0",
                            language="en",
                            verification_notes=(
                                "Texto original conservado; entidades HTML decodificadas."
                            ),
                            is_primary=True,
                        )
                    ],
                )
            )
        return results
