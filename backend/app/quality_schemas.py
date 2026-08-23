from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models import DuplicateAction, ItemKind


class QualityItem(BaseModel):
    id: str
    title: str
    prompt: str
    canonical_answer: str
    category: str
    difficulty: int
    kind: ItemKind
    volatile: bool
    valid_as_of: datetime | None


class DuplicateSignal(BaseModel):
    reason: Literal[
        "external_id",
        "entity_id",
        "answer_category",
        "prompt",
        "text_similarity",
        "embedding",
    ]
    score: float


class DuplicatePair(BaseModel):
    first: QualityItem
    second: QualityItem
    signals: list[DuplicateSignal]
    best_score: float


class DuplicateResolutionRequest(BaseModel):
    primary_item_id: str
    secondary_item_id: str
    action: DuplicateAction


class DuplicateResolutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: str
    primary_item_id: str
    secondary_item_id: str
    action: DuplicateAction
    details: dict[str, object]
    created_at: datetime


class EmbeddingRefreshRequest(BaseModel):
    model: str | None = None
    limit: int = Field(default=200, ge=1, le=1000)


class EmbeddingRefreshResult(BaseModel):
    model: str
    embedded: int
    cached: int


class RelationCreate(BaseModel):
    target_item_id: str
    relation_type: str = Field(min_length=2, max_length=60)


class RelationRead(BaseModel):
    id: str
    source_item_id: str
    source_title: str
    target_item_id: str
    target_title: str
    relation_type: str


class ReviewHistoryEntry(BaseModel):
    id: str
    card_id: str
    reviewed_at: datetime
    rating: str
    classification: str
    was_correct: bool
    was_partial: bool
    was_doubtful: bool
    was_late_recall: bool
    response_time_ms: int
    user_answer: str


class WeakCategory(BaseModel):
    category: str
    attempts: int
    accuracy: float
    secure_rate: float
    priority: int


class DifficultyPerformance(BaseModel):
    difficulty: int
    attempts: int
    accuracy: float
    secure_rate: float


class WeeklyPerformance(BaseModel):
    week: str
    attempts: int
    accuracy: float
    secure_rate: float


class QualityRecommendation(BaseModel):
    kind: Literal[
        "category",
        "overdue",
        "reformulate",
        "volatile",
        "confusion",
    ]
    title: str
    reason: str
    item_id: str | None = None
    category: str | None = None
    priority: int = Field(ge=1, le=100)


class QualityOverview(BaseModel):
    estimated_retention: float
    mastered_words: int
    forgotten_items: int
    stale_volatile: list[QualityItem]
    weak_categories: list[WeakCategory]
    difficulty_performance: list[DifficultyPerformance]
    weekly_performance: list[WeeklyPerformance]
    recommendations: list[QualityRecommendation]
    relation_count: int
    duplicate_count: int
