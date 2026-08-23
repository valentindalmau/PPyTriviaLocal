from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from backend.app.models import (
    CardType,
    EvaluationClassification,
    ItemKind,
    ItemStatus,
    ReviewRating,
    VerificationLevel,
)


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)


class AliasCreate(BaseModel):
    alias: str = Field(min_length=1, max_length=240)
    is_preferred: bool = False


class AliasRead(APIModel):
    id: str
    alias: str
    normalized_alias: str
    is_preferred: bool


class SourceCreate(BaseModel):
    provider: str = Field(min_length=1, max_length=80)
    url: HttpUrl
    title: str = Field(min_length=1, max_length=300)
    external_id: str | None = None
    license: str | None = None
    language: str = "es"
    verification_notes: str | None = None
    is_primary: bool = False


class SourceRead(APIModel):
    id: str
    provider: str
    url: str
    title: str
    external_id: str | None
    license: str | None
    retrieved_at: datetime
    language: str
    verification_notes: str | None
    is_primary: bool


class VocabularyInput(BaseModel):
    word: str
    part_of_speech: str | None = None
    definition: str
    secondary_meanings: list[str] = Field(default_factory=list)
    etymology: str | None = None
    usage_example: str | None = None
    synonyms: list[str] = Field(default_factory=list)
    antonyms: list[str] = Field(default_factory=list)
    confusable_words: list[str] = Field(default_factory=list)
    semantic_family: list[str] = Field(default_factory=list)
    rosco_hint: str | None = None
    starts_with_letter: str | None = None
    contains_letter: str | None = None


class VocabularyRead(VocabularyInput, APIModel):
    knowledge_item_id: str


class ItemBase(BaseModel):
    kind: ItemKind = ItemKind.fact
    language: str = "es"
    title: str = Field(min_length=1, max_length=240)
    prompt: str = Field(min_length=1)
    canonical_answer: str = Field(min_length=1)
    explanation: str = ""
    category: str = Field(min_length=1, max_length=100)
    subcategory: str | None = None
    difficulty: int = Field(default=3, ge=1, le=5)
    status: ItemStatus = ItemStatus.needs_review
    verification_level: VerificationLevel = VerificationLevel.unverified
    canonical_entity_id: str | None = None
    volatile: bool = False
    valid_as_of: datetime | None = None

    @model_validator(mode="after")
    def enforce_review_policy(self) -> ItemBase:
        if (
            self.status == ItemStatus.verified
            and self.verification_level == VerificationLevel.unverified
        ):
            raise ValueError("Un elemento verificado debe indicar un nivel de verificación")
        return self


class ItemCreate(ItemBase):
    aliases: list[AliasCreate] = Field(default_factory=list)
    sources: list[SourceCreate] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    vocabulary: VocabularyInput | None = None
    create_card: bool = True


class ItemUpdate(BaseModel):
    kind: ItemKind | None = None
    language: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=240)
    prompt: str | None = Field(default=None, min_length=1)
    canonical_answer: str | None = Field(default=None, min_length=1)
    explanation: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=100)
    subcategory: str | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    status: ItemStatus | None = None
    verification_level: VerificationLevel | None = None
    canonical_entity_id: str | None = None
    volatile: bool | None = None
    valid_as_of: datetime | None = None


class CardRead(APIModel):
    id: str
    knowledge_item_id: str
    card_type: CardType
    front: str
    back: str
    active: bool
    due_at: datetime
    last_reviewed_at: datetime | None


class ItemRead(APIModel):
    id: str
    kind: ItemKind
    language: str
    title: str
    prompt: str
    canonical_answer: str
    explanation: str
    category: str
    subcategory: str | None
    difficulty: int
    status: ItemStatus
    verification_level: VerificationLevel
    normalized_answer: str
    canonical_entity_id: str | None
    volatile: bool
    valid_as_of: datetime | None
    created_at: datetime
    updated_at: datetime
    aliases: list[AliasRead]
    sources: list[SourceRead]
    cards: list[CardRead]
    vocabulary: VocabularyRead | None


class ItemList(BaseModel):
    items: list[ItemRead]
    total: int
    limit: int
    offset: int


class EvaluationRequest(BaseModel):
    answer: str = ""
    response_time_ms: int = Field(default=0, ge=0)
    doubtful: bool = False
    allow_without_accents: bool | None = None


class EvaluationRead(BaseModel):
    classification: EvaluationClassification
    normalized_answer: str
    matched_value: str | None = None
    distance: int | None = None
    reason: str
    suggested_rating: ReviewRating


class RatingRequest(BaseModel):
    rating: ReviewRating
    user_answer: str = ""
    classification: EvaluationClassification
    response_time_ms: int = Field(default=0, ge=0)
    doubtful: bool = False
    late_recall: bool = False
    session_id: str | None = None


class RatingResult(BaseModel):
    card: CardRead
    next_due_at: datetime
    review_log_id: str


class StudySessionCreate(BaseModel):
    session_type: str = "daily_review"
    configuration: dict[str, str | int | bool | float] = Field(default_factory=dict)
    categories: list[str] = Field(default_factory=list)
    difficulty: int | None = Field(default=None, ge=1, le=5)


class StudySessionRead(APIModel):
    id: str
    session_type: str
    started_at: datetime
    finished_at: datetime | None
    configuration: dict[str, str | int | bool | float]
    question_count: int
    correct_count: int
    incorrect_count: int
    partial_count: int
    duration_ms: int
    categories: list[str]
    difficulty: int | None


class DueCardRead(CardRead):
    item: ItemRead


class DashboardRead(BaseModel):
    due_cards: int
    total_items: int
    verified_items: int
    new_cards: int
    reviewed_today: int
    accuracy_30d: float
    safe_accuracy_30d: float
    partial_30d: int
    average_response_ms_30d: int
    category_performance: list[CategoryPerformance]


class CategoryPerformance(BaseModel):
    category: str
    attempts: int
    correct: int
    accuracy: float


class ImportResult(BaseModel):
    created: int
    skipped: int
    errors: list[str]


class BackupRead(BaseModel):
    id: str
    filename: str
    created_at: datetime
    size_bytes: int


class RestoreRequest(BaseModel):
    confirmation: str


class SettingsRead(BaseModel):
    desired_retention: float
    ignore_accents: bool
    ollama_chat_model: str | None = None
    ollama_embedding_model: str | None = None
    volatile_max_age_days: int = 90


class SettingsUpdate(BaseModel):
    desired_retention: float | None = Field(default=None, ge=0.70, le=0.99)
    ignore_accents: bool | None = None
    ollama_chat_model: str | None = Field(default=None, max_length=160)
    ollama_embedding_model: str | None = Field(default=None, max_length=160)
    volatile_max_age_days: int | None = Field(default=None, ge=1, le=3650)
