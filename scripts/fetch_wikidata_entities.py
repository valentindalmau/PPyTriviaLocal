"""Descarga entidades de Wikidata para construir trivia factual.

El servicio SPARQL de Wikidata rechaza el tráfico automatizado de muchas redes
(HTTP 403 por política de robots), así que la exploración se hace con la API de
acción de es.wikipedia y la resolución con `wbgetentities`, que sí responde.

El resultado se cachea en `.tmp/wikidata_cache.json`: volver a correrlo no
vuelve a pedir lo que ya bajó.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHE = PROJECT_ROOT / ".tmp" / "wikidata_cache.json"
# Wikimedia devuelve 403 a cualquier User-Agent sin contacto (política de bots).
USER_AGENT = os.environ.get(
    "CULTURA_HTTP_USER_AGENT",
    "cultura-local/1.2.0 (local learning app; "
    "+https://github.com/cultura-local/cultura-local)",
)
WIKIPEDIA_API = "https://es.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
BATCH = 50
PAUSE_SECONDS = 0.4

# Propiedades que alguna plantilla usa como respuesta: son las únicas cuyas
# etiquetas en español hay que resolver.
ANSWER_PROPERTIES = frozenset(
    {
        "P17", "P19", "P22", "P25", "P30", "P36", "P37", "P38", "P50", "P57",
        "P61", "P86", "P112", "P135", "P138", "P170", "P246", "P403", "P610",
        "P641",
    }
)

# Cada entrada es (tipo, nombre). `cat` recorre una categoría, `links` toma los
# enlaces de un anexo. El ruido no molesta: las plantillas exigen la propiedad
# concreta, así que una página que no corresponde simplemente no genera nada.
HARVEST: tuple[tuple[str, str], ...] = (
    ("links", "Anexo:Países"),
    ("links", "Anexo:Capitales de Europa"),
    ("links", "Anexo:Capitales de Estado por población"),
    ("links", "Anexo:Provincias de Argentina"),
    ("links", "Anexo:Países por población"),
    ("links", "Anexo:Ríos más largos del mundo"),
    ("links", "Anexo:Montañas más altas del mundo"),
    ("links", "Anexo:Lagos más grandes del mundo"),
    ("links", "Anexo:Desiertos más grandes del mundo"),
    ("links", "Anexo:Elementos químicos"),
    ("links", "Anexo:Cuerpos menores del sistema solar"),
    ("links", "Anexo:Premio Nobel de Literatura"),
    ("links", "Anexo:Premio Nobel de Física"),
    ("links", "Anexo:Premio Nobel de Química"),
    ("links", "Anexo:Ganadores del Premio Nobel de la Paz"),
    ("links", "Anexo:Ganadoras del Premio Óscar a la mejor película"),
    ("links", "Anexo:Copa Mundial de Fútbol"),
    ("links", "Anexo:Juegos Olímpicos"),
    ("links", "Anexo:Obras de William Shakespeare"),
    ("links", "Anexo:Personajes de la mitología griega"),
    ("links", "Anexo:Dioses de la mitología romana"),
    ("links", "Anexo:Dioses de la mitología nórdica"),
    ("links", "Anexo:Huesos del cuerpo humano"),
    ("links", "Anexo:Instrumentos musicales"),
    ("cat", "Elementos químicos"),
    ("cat", "Planetas del sistema solar"),
    ("cat", "Mitología griega"),
    ("cat", "Mitología romana"),
    ("cat", "Mitología nórdica"),
    ("cat", "Mitología egipcia"),
    ("cat", "Novelas del siglo XIX"),
    ("cat", "Novelas del siglo XX"),
    ("cat", "Novelas de España"),
    ("cat", "Literatura de Argentina"),
    ("cat", "Cuadros de Francisco de Goya"),
    ("cat", "Cuadros de Diego Velázquez"),
    ("cat", "Cuadros de Pablo Picasso"),
    ("cat", "Cuadros de Vincent van Gogh"),
    ("cat", "Cuadros de Salvador Dalí"),
    ("cat", "Cuadros del Museo del Prado"),
    ("cat", "Pintura del Renacimiento"),
    ("cat", "Óperas"),
    ("cat", "Sinfonías"),
    ("cat", "Ríos de América del Sur"),
    ("cat", "Volcanes de América"),
    ("cat", "Capitales de América"),
    ("cat", "Capitales de Asia"),
    ("cat", "Capitales de África"),
    ("cat", "Ciudades de Argentina"),
    ("cat", "Batallas del siglo XIX"),
    ("cat", "Batallas de la Segunda Guerra Mundial"),
    ("cat", "Tratados internacionales"),
    ("cat", "Filósofos de la Antigua Grecia"),
    ("cat", "Físicos de Alemania"),
    ("cat", "Exploradores"),
    ("cat", "Inventos"),
    ("cat", "Constelaciones"),
    # Refuerzo de los dominios que quedaban flojos frente a geografía.
    ("cat", "Novelas en español"),
    ("cat", "Novelas de Reino Unido"),
    ("cat", "Novelas de Francia"),
    ("cat", "Novelas de Estados Unidos"),
    ("cat", "Novelas de Rusia"),
    ("cat", "Obras de teatro"),
    ("cat", "Poemas"),
    ("cat", "Cuadros del siglo XVI"),
    ("cat", "Cuadros del siglo XVII"),
    ("cat", "Cuadros del siglo XVIII"),
    ("cat", "Cuadros del siglo XIX"),
    ("cat", "Cuadros del siglo XX"),
    ("cat", "Museos de arte"),
    ("cat", "Esculturas"),
    ("cat", "Películas ganadoras del premio Óscar a la mejor película"),
    ("cat", "Óperas de Giuseppe Verdi"),
    ("cat", "Óperas de Wolfgang Amadeus Mozart"),
    ("cat", "Criaturas de la mitología griega"),
    ("cat", "Héroes de la mitología griega"),
    ("cat", "Deportes de pelota"),
    ("cat", "Enfermedades"),
    ("cat", "Tratados de paz"),
    ("cat", "Revoluciones"),
    ("cat", "Batallas de las guerras napoleónicas"),
    ("cat", "Matemáticos"),
    ("cat", "Biólogos"),
    ("cat", "Físicos"),
)


def client() -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=45,
        follow_redirects=True,
    )


def _request(session: httpx.Client, url: str, params: dict[str, str]) -> dict[str, Any]:
    for attempt in range(4):
        try:
            response = session.get(url, params=params)
            if response.status_code == 403:
                raise SystemExit(
                    "Wikimedia respondió 403 por política de bots. El User-Agent "
                    "tiene que incluir una forma de contacto (URL o correo). "
                    "Ajustá CULTURA_HTTP_USER_AGENT.\n"
                    f"Respuesta: {response.text[:160]}"
                )
            if response.status_code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            response.raise_for_status()
            payload: dict[str, Any] = response.json()
            return payload
        except (httpx.HTTPError, json.JSONDecodeError):
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))
    return {}


def harvest_category(session: httpx.Client, name: str, limit: int) -> list[str]:
    titles: list[str] = []
    continuation: str | None = None
    while len(titles) < limit:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": f"Categoría:{name}",
            "cmlimit": "500",
            "cmnamespace": "0",
            "format": "json",
            "formatversion": "2",
        }
        if continuation:
            params["cmcontinue"] = continuation
        payload = _request(session, WIKIPEDIA_API, params)
        members = payload.get("query", {}).get("categorymembers", [])
        titles.extend(str(member["title"]) for member in members)
        continuation = payload.get("continue", {}).get("cmcontinue")
        if not continuation:
            break
        time.sleep(PAUSE_SECONDS)
    return titles[:limit]


def harvest_links(session: httpx.Client, title: str, limit: int) -> list[str]:
    titles: list[str] = []
    continuation: str | None = None
    while len(titles) < limit:
        params = {
            "action": "query",
            "titles": title,
            "prop": "links",
            "plnamespace": "0",
            "pllimit": "500",
            "format": "json",
            "formatversion": "2",
        }
        if continuation:
            params["plcontinue"] = continuation
        payload = _request(session, WIKIPEDIA_API, params)
        pages = payload.get("query", {}).get("pages", [])
        if not pages or "links" not in pages[0]:
            break
        titles.extend(str(link["title"]) for link in pages[0]["links"])
        continuation = payload.get("continue", {}).get("plcontinue")
        if not continuation:
            break
        time.sleep(PAUSE_SECONDS)
    return titles[:limit]


def harvest_titles(session: httpx.Client, per_source: int) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for kind, name in HARVEST:
        try:
            found = (
                harvest_category(session, name, per_source)
                if kind == "cat"
                else harvest_links(session, name, per_source)
            )
        except httpx.HTTPError as error:
            print(f"  ! {name}: {type(error).__name__}")
            continue
        added = 0
        for title in found:
            if title in seen or ":" in title:
                continue
            seen.add(title)
            ordered.append(title)
            added += 1
        print(f"  {name[:52]:54} +{added:4}  (total {len(ordered)})")
        time.sleep(PAUSE_SECONDS)
    return ordered


def fetch_entities_by_title(session: httpx.Client, titles: list[str]) -> dict[str, Any]:
    """Resuelve títulos de es.wikipedia a entidades de Wikidata con sus claims."""
    entities: dict[str, Any] = {}
    for start in range(0, len(titles), BATCH):
        chunk = titles[start : start + BATCH]
        payload = _request(
            session,
            WIKIDATA_API,
            {
                "action": "wbgetentities",
                "sites": "eswiki",
                "titles": "|".join(chunk),
                # Sin `sitefilter`: la cantidad de enlaces interlingüísticos es
                # el indicador de notoriedad que calibra la dificultad, y
                # filtrando por eswiki siempre daría 1.
                "props": "labels|claims|sitelinks",
                "languages": "es",
                "format": "json",
                "formatversion": "2",
            },
        )
        for qid, entity in (payload.get("entities") or {}).items():
            if qid.startswith("Q") and "missing" not in entity:
                entities[qid] = _compact(entity)
        print(f"  entidades {min(start + BATCH, len(titles))}/{len(titles)} -> {len(entities)}")
        time.sleep(PAUSE_SECONDS)
    return entities


def fetch_labels(session: httpx.Client, qids: list[str]) -> dict[str, str]:
    """Etiquetas en español para las entidades que aparecen como respuesta."""
    labels: dict[str, str] = {}
    for start in range(0, len(qids), BATCH):
        chunk = qids[start : start + BATCH]
        payload = _request(
            session,
            WIKIDATA_API,
            {
                "action": "wbgetentities",
                "ids": "|".join(chunk),
                "props": "labels|aliases|sitelinks",
                "languages": "es",
                "sitefilter": "eswiki",
                "format": "json",
                "formatversion": "2",
            },
        )
        for qid, entity in (payload.get("entities") or {}).items():
            label = (entity.get("labels") or {}).get("es", {}).get("value")
            if label:
                labels[qid] = str(label)
        print(f"  etiquetas {min(start + BATCH, len(qids))}/{len(qids)}")
        time.sleep(PAUSE_SECONDS)
    return labels


def _compact(entity: dict[str, Any]) -> dict[str, Any]:
    """Guarda solo lo que las plantillas necesitan."""
    claims: dict[str, list[dict[str, Any]]] = {}
    for prop, statements in (entity.get("claims") or {}).items():
        kept: list[dict[str, Any]] = []
        for statement in statements:
            snak = statement.get("mainsnak") or {}
            if snak.get("snaktype") != "value":
                continue
            kept.append(
                {
                    "rank": statement.get("rank"),
                    "type": snak.get("datatype"),
                    "value": (snak.get("datavalue") or {}).get("value"),
                    "qualifiers": sorted(statement.get("qualifiers", {})),
                }
            )
        if kept:
            claims[prop] = kept
    return {
        "id": entity.get("id"),
        "label": (entity.get("labels") or {}).get("es", {}).get("value"),
        "sitelinks": len(entity.get("sitelinks") or {}),
        "claims": claims,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga entidades de Wikidata para trivia.")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--per-source", type=int, default=400)
    parser.add_argument("--refresh", action="store_true", help="Ignora la caché existente.")
    args = parser.parse_args()

    args.cache.parent.mkdir(parents=True, exist_ok=True)
    cached: dict[str, Any] = {}
    if args.cache.is_file() and not args.refresh:
        cached = json.loads(args.cache.read_text(encoding="utf-8"))
        print(f"Caché previa: {len(cached.get('entities', {}))} entidades")

    def save(entities: dict[str, Any], labels: dict[str, str]) -> None:
        args.cache.write_text(
            json.dumps({"entities": entities, "labels": labels}, ensure_ascii=False),
            encoding="utf-8",
        )

    with client() as session:
        print("Explorando es.wikipedia...")
        titles = harvest_titles(session, args.per_source)
        print(f"Títulos únicos: {len(titles)}")
        print("Resolviendo entidades en Wikidata...")
        fresh = fetch_entities_by_title(session, titles)
        # Lo recién bajado gana: si no, una caché vieja pisa la corrección.
        entities = dict(cached.get("entities") or {})
        entities.update(fresh)
        labels = dict(cached.get("labels") or {})
        # Checkpoint: bajar entidades es la parte cara, no se vuelve a pagar si
        # el proceso se corta durante las etiquetas.
        save(entities, labels)
        print(f"Checkpoint: {len(entities)} entidades guardadas")

        # Solo hacen falta las etiquetas de los valores que alguna plantilla usa
        # como respuesta. Pedirlas todas multiplica las llamadas por diez.
        referenced: set[str] = set()
        for entity in entities.values():
            for prop, statements in entity["claims"].items():
                if prop not in ANSWER_PROPERTIES:
                    continue
                for statement in statements:
                    value = statement["value"]
                    if isinstance(value, dict) and "id" in value:
                        referenced.add(str(value["id"]))
        missing = sorted(referenced - set(labels))
        print(f"Etiquetas faltantes: {len(missing)}")
        labels.update(fetch_labels(session, missing))

    for qid, entity in entities.items():
        if entity.get("label"):
            labels.setdefault(qid, str(entity["label"]))

    args.cache.write_text(
        json.dumps({"entities": entities, "labels": labels}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Entidades: {len(entities)}  Etiquetas: {len(labels)}")
    print(f"Archivo: {args.cache}")


if __name__ == "__main__":
    main()
