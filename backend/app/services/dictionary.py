from __future__ import annotations

import hashlib, json, random, time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

import httpx

def normalize_lemma(value: str) -> str:
    return " ".join(value.casefold().strip().split())

@dataclass(frozen=True)
class DictionaryArticle:
    lemma: str
    display_headword: str
    senses: list[dict[str, Any]]
    external_id: str | None = None
    homograph_number: int | None = None
    part_of_speech: str | None = None
    etymology: str | None = None
    variants: list[str] | None = None

class DictionaryProvider(Protocol):
    def fetch(self, lemma: str) -> DictionaryArticle | None: ...

class JsonDictionaryProvider:
    def __init__(self, payload: dict[str, Any] | list[dict[str, Any]]):
        self._items = payload if isinstance(payload, list) else payload.get("entries", [])
    def fetch(self, lemma: str) -> DictionaryArticle | None:
        key = normalize_lemma(lemma)
        for raw in self._items:
            if normalize_lemma(str(raw.get("lemma", raw.get("headword", "")))) != key: continue
            senses = raw.get("senses", raw.get("meanings", []))
            return DictionaryArticle(lemma=str(raw.get("lemma", lemma)), display_headword=str(raw.get("display_headword", raw.get("headword", lemma))), senses=[dict(s) if isinstance(s, dict) else {"definition": str(s)} for s in senses], external_id=raw.get("external_id"), homograph_number=raw.get("homograph_number"), part_of_speech=raw.get("part_of_speech"), etymology=raw.get("etymology"), variants=raw.get("variants", []))
        return None

class DLEUnofficialProvider:
    """Minimal, replaceable HTTP adapter. It never bypasses access controls."""
    def __init__(self, endpoint: str, cache_dir: Path, user_agent: str = "cultura-local/1.0", interval: float = 1.0, timeout: float = 20.0):
        self.endpoint, self.cache_dir, self.interval, self.timeout = endpoint, cache_dir, interval, timeout
        self.user_agent = user_agent
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    def fetch(self, lemma: str) -> DictionaryArticle | None:
        key = hashlib.sha256(lemma.encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists(): raw = json.loads(path.read_text(encoding="utf-8"))
        else:
            time.sleep(max(0, self.interval))
            response = None
            for attempt in range(4):
                try:
                    response = httpx.get(self.endpoint, params={"q": lemma}, headers={"User-Agent": self.user_agent}, timeout=self.timeout)
                except httpx.TransportError:
                    if attempt == 3: raise
                    time.sleep((2 ** attempt) + random.random())
                    continue
                if response.status_code in (403, 401):
                    raise RuntimeError(f"DLE rechazó la petición ({response.status_code})")
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == 3: response.raise_for_status()
                    retry_after = response.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after and retry_after.isdigit() else (2 ** attempt) + random.random())
                    continue
                break
            assert response is not None
            response.raise_for_status()
            raw = response.json()
            path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        return JsonDictionaryProvider(raw).fetch(lemma)

class RaeApiProvider:
    """Adaptador para rae-api.com; requiere que el usuario proporcione su key."""
    def __init__(self, api_key: str | None = None, cache_dir: Path = Path("data/dictionary-cache"), interval: float = 6.0, timeout: float = 20.0):
        self.api_key, self.cache_dir, self.interval, self.timeout = api_key, cache_dir, interval, timeout
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def fetch(self, lemma: str) -> DictionaryArticle | None:
        key = hashlib.sha256(f"rae-api:{lemma}".encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
        else:
            time.sleep(max(0, self.interval))
            headers = {"User-Agent": "cultura-local/1.0"}
            params = {"api_key": self.api_key} if self.api_key else {}
            response = httpx.get(f"https://rae-api.com/api/words/{quote(lemma)}", headers=headers, params=params, timeout=self.timeout)
            if response.status_code in (401, 403, 429):
                raise RuntimeError(f"rae-api rechazó la petición ({response.status_code}); configure una API key o espere el límite")
            response.raise_for_status(); raw = response.json()
            path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        return JsonDictionaryProvider(raw).fetch(lemma)

def article_checksum(article: DictionaryArticle) -> str:
    return hashlib.sha256(json.dumps(article.__dict__, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
