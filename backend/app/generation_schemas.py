from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from backend.app.models import (
    CandidateStatus,
    GenerationStatus,
    ItemKind,
    VerificationLevel,
)
from backend.app.schemas import AliasCreate, SourceCreate, VocabularyInput

GenerationContentType = Literal[
    "vocabulary",
    "trivia",
    "fact",
    "question",
    "person",
    "place",
    "date",
    "work",
    "concept",
    "rosco",
]
GenerationProvider = Literal[
    "wikidata",
    "wikipedia",
    "wiktionary",
    "open_trivia_db",
    "ollama",
    "manual",
]


def _default_content_types() -> list[GenerationContentType]:
    return ["trivia"]


class GenerationSpec(BaseModel):
    content_types: list[GenerationContentType] = Field(
        default_factory=_default_content_types
    )
    categories: list[str] = Field(default_factory=list)
    difficulty_min: int = Field(default=2, ge=1, le=5)
    difficulty_max: int = Field(default=4, ge=1, le=5)
    count: int = Field(default=10, ge=1, le=50)
    language: str = Field(default="es", min_length=2, max_length=12)
    argentina_bias: float = Field(default=0.0, ge=0, le=1)
    technology_bias: float = Field(default=0.0, ge=0, le=1)
    exclude_mastered: bool = True
    require_sources: bool = True
    query: str = ""

    @model_validator(mode="after")
    def validate_difficulty(self) -> GenerationSpec:
        if self.difficulty_min > self.difficulty_max:
            raise ValueError("La dificultad mínima no puede superar la máxima")
        return self


class ParseGenerationRequest(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    use_ollama: bool = False
    model: str | None = None


class ParsedGeneration(BaseModel):
    spec: GenerationSpec
    parser: Literal["rules", "ollama"]
    warnings: list[str] = Field(default_factory=list)


class GenerationRunRequest(BaseModel):
    original_text: str = Field(default="", max_length=2000)
    spec: GenerationSpec
    provider: GenerationProvider
    model: str | None = None
    wikidata_template: str = "countries_capitals"
    open_trivia_category: int | None = Field(default=None, ge=9, le=32)
    open_trivia_difficulty: Literal["easy", "medium", "hard"] | None = None
    open_trivia_type: Literal["multiple", "boolean"] | None = None
    translate_with_ollama: bool = False


class CandidateDraft(BaseModel):
    kind: ItemKind = ItemKind.fact
    language: str = "es"
    title: str = Field(min_length=1, max_length=240)
    prompt: str = Field(min_length=1)
    canonical_answer: str = Field(min_length=1)
    explanation: str = ""
    category: str = Field(min_length=1, max_length=100)
    subcategory: str | None = None
    difficulty: int = Field(default=3, ge=1, le=5)
    verification_level: VerificationLevel = VerificationLevel.unverified
    aliases: list[AliasCreate] = Field(default_factory=list)
    sources: list[SourceCreate] = Field(default_factory=list)
    vocabulary: VocabularyInput | None = None
    canonical_entity_id: str | None = None
    volatile: bool = False
    valid_as_of: datetime | None = None
    generated_by_llm: bool = False
    translated: bool = False


class CandidateUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    prompt: str | None = Field(default=None, min_length=1)
    canonical_answer: str | None = Field(default=None, min_length=1)
    explanation: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=100)
    subcategory: str | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    aliases: list[AliasCreate] | None = None
    sources: list[SourceCreate] | None = None
    vocabulary: VocabularyInput | None = None
    volatile: bool | None = None
    valid_as_of: datetime | None = None


class ManualCandidateRequest(CandidateDraft):
    source_url: HttpUrl | None = None
    source_title: str | None = None
    notes: str | None = None


class DuplicateMatch(BaseModel):
    item_id: str
    title: str
    reason: Literal["external_id", "entity_id", "answer_category", "prompt", "fts"]
    score: float


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: str
    generation_request_id: str
    source_provider: str
    kind: ItemKind
    language: str
    title: str
    prompt: str
    canonical_answer: str
    explanation: str
    category: str
    subcategory: str | None
    difficulty: int
    status: CandidateStatus
    verification_level: VerificationLevel
    aliases: list[dict[str, object]]
    sources: list[dict[str, object]]
    vocabulary: dict[str, object] | None
    canonical_entity_id: str | None
    volatile: bool
    valid_as_of: datetime | None
    generated_by_llm: bool
    translated: bool
    duplicate_candidates: list[dict[str, object]]
    created_at: datetime
    reviewed_at: datetime | None
    promoted_item_id: str | None


class GenerationRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: str
    original_text: str
    spec: dict[str, object]
    provider: str
    status: GenerationStatus
    requested_count: int
    generated_count: int
    errors: list[str]
    model_name: str | None
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None
    candidates: list[CandidateRead]


class CandidateList(BaseModel):
    items: list[CandidateRead]
    total: int
    needs_review: int


class OllamaModel(BaseModel):
    name: str
    size: int | None = None
    parameter_size: str | None = None
    quantization_level: str | None = None


class OllamaStatus(BaseModel):
    available: bool
    base_url: str
    models: list[OllamaModel] = Field(default_factory=list)
    error: str | None = None


class SourceCapabilities(BaseModel):
    providers: list[GenerationProvider]
    wikidata_templates: list[str]
    manual_references: list[dict[str, str]]
    ollama: OllamaStatus
