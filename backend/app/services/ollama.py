from __future__ import annotations

import json
from typing import cast

import httpx
from pydantic import BaseModel, Field, ValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.app.generation_schemas import (
    CandidateDraft,
    GenerationSpec,
    OllamaModel,
    OllamaStatus,
)
from backend.app.models import ItemKind, VerificationLevel


class OllamaError(RuntimeError):
    pass


class OllamaCandidate(BaseModel):
    kind: ItemKind = ItemKind.fact
    title: str
    prompt: str
    canonical_answer: str
    explanation: str
    category: str
    difficulty: int = Field(ge=1, le=5)


class OllamaCandidateList(BaseModel):
    items: list[OllamaCandidate]


class OllamaTranslation(BaseModel):
    title: str
    prompt: str
    canonical_answer: str
    explanation: str


@retry(
    retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=0.25, max=1),
    reraise=True,
)
def _post_json(
    client: httpx.Client, url: str, payload: dict[str, object]
) -> dict[str, object]:
    response = client.post(url, json=payload)
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, dict):
        raise OllamaError("Ollama devolvió un formato inesperado.")
    return cast(dict[str, object], body)


class OllamaLLMProvider:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def status(self) -> OllamaStatus:
        try:
            with httpx.Client(timeout=min(self.timeout_seconds, 2.0)) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                payload = response.json()
            if not isinstance(payload, dict):
                raise OllamaError("Respuesta de modelos inválida.")
            raw_models = payload.get("models", [])
            models: list[OllamaModel] = []
            if isinstance(raw_models, list):
                for raw in raw_models:
                    if not isinstance(raw, dict):
                        continue
                    details = raw.get("details")
                    details_map = details if isinstance(details, dict) else {}
                    name = raw.get("name")
                    if not isinstance(name, str):
                        continue
                    size = raw.get("size")
                    models.append(
                        OllamaModel(
                            name=name,
                            size=size if isinstance(size, int) else None,
                            parameter_size=(
                                str(details_map["parameter_size"])
                                if details_map.get("parameter_size") is not None
                                else None
                            ),
                            quantization_level=(
                                str(details_map["quantization_level"])
                                if details_map.get("quantization_level") is not None
                                else None
                            ),
                        )
                    )
            return OllamaStatus(
                available=True, base_url=self.base_url, models=models
            )
        except (httpx.HTTPError, OllamaError, ValueError) as exc:
            return OllamaStatus(
                available=False,
                base_url=self.base_url,
                error=f"No se pudo conectar con Ollama: {exc}",
            )

    def _structured(
        self,
        model: str,
        prompt: str,
        schema: dict[str, object],
    ) -> str:
        payload: dict[str, object] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "format": schema,
            "options": {"temperature": 0},
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = _post_json(client, f"{self.base_url}/api/chat", payload)
        except httpx.HTTPError as exc:
            raise OllamaError(f"Falló la consulta a Ollama: {exc}") from exc
        message = response.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise OllamaError("Ollama no devolvió `message.content`.")
        return cast(str, message["content"])

    def parse_spec(self, text: str, model: str) -> GenerationSpec:
        prompt = (
            "Convertí la solicitud del usuario en una especificación de generación. "
            "No agregues fuentes ni URLs. Usá categorías breves en snake_case. "
            "Los tipos válidos son vocabulary, trivia, fact, question, person, place, "
            "date, work, concept y rosco. Respondé únicamente con el JSON del esquema.\n\n"
            f"Solicitud: {text}\n\nEsquema: "
            f"{json.dumps(GenerationSpec.model_json_schema(), ensure_ascii=False)}"
        )
        try:
            return GenerationSpec.model_validate_json(
                self._structured(model, prompt, GenerationSpec.model_json_schema())
            )
        except ValidationError as exc:
            raise OllamaError(f"La especificación de Ollama no es válida: {exc}") from exc

    def generate(self, spec: GenerationSpec, model: str) -> list[CandidateDraft]:
        prompt = (
            "Redactá borradores de estudio en español. No inventes URLs ni cites fuentes. "
            "Las respuestas deben ser breves e inequívocas. Todos los resultados serán "
            "revisados por una persona antes de activarse. Respondé únicamente con JSON.\n\n"
            f"Especificación: {spec.model_dump_json()}\n\n"
            f"Esquema: {json.dumps(OllamaCandidateList.model_json_schema(), ensure_ascii=False)}"
        )
        try:
            parsed = OllamaCandidateList.model_validate_json(
                self._structured(
                    model, prompt, OllamaCandidateList.model_json_schema()
                )
            )
        except ValidationError as exc:
            raise OllamaError(f"Los borradores de Ollama no son válidos: {exc}") from exc
        return [
            CandidateDraft(
                **candidate.model_dump(),
                language=spec.language,
                verification_level=VerificationLevel.unverified,
                generated_by_llm=True,
            )
            for candidate in parsed.items[: spec.count]
        ]

    def translate(
        self, candidate: CandidateDraft, model: str
    ) -> CandidateDraft:
        prompt = (
            "Traducí al español estos cuatro campos sin añadir hechos ni URLs. "
            "Conservá nombres propios y la respuesta exacta cuando corresponda. "
            "Respondé únicamente con JSON.\n\n"
            f"{json.dumps({
                'title': candidate.title,
                'prompt': candidate.prompt,
                'canonical_answer': candidate.canonical_answer,
                'explanation': candidate.explanation,
            }, ensure_ascii=False)}"
        )
        try:
            translated = OllamaTranslation.model_validate_json(
                self._structured(
                    model, prompt, OllamaTranslation.model_json_schema()
                )
            )
        except ValidationError as exc:
            raise OllamaError(f"La traducción de Ollama no es válida: {exc}") from exc
        values = candidate.model_dump()
        values.update(translated.model_dump())
        values.update(
            language="es",
            verification_level=VerificationLevel.unverified,
            generated_by_llm=True,
            translated=True,
        )
        return CandidateDraft.model_validate(values)

    def embed(self, texts: list[str], model: str) -> list[list[float]]:
        if not texts:
            return []
        payload: dict[str, object] = {
            "model": model,
            "input": texts,
            "truncate": True,
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = _post_json(
                    client, f"{self.base_url}/api/embed", payload
                )
        except httpx.HTTPError as exc:
            raise OllamaError(f"Falló el modelo de embeddings: {exc}") from exc
        raw_embeddings = response.get("embeddings")
        if not isinstance(raw_embeddings, list):
            raise OllamaError("Ollama no devolvió `embeddings`.")
        result: list[list[float]] = []
        for raw_vector in raw_embeddings:
            if not isinstance(raw_vector, list):
                raise OllamaError("Ollama devolvió un vector inválido.")
            vector: list[float] = []
            for value in raw_vector:
                if not isinstance(value, (int, float)):
                    raise OllamaError("Ollama devolvió un valor de embedding inválido.")
                vector.append(float(value))
            result.append(vector)
        if len(result) != len(texts):
            raise OllamaError("Ollama devolvió una cantidad inesperada de embeddings.")
        return result
