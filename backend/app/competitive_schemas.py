from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models import (
    CognitiveOutcome,
    CompetitiveMode,
    EvaluationClassification,
    SessionStatus,
)


class CompetitiveCreate(BaseModel):
    mode: CompetitiveMode
    count: int = Field(default=10, ge=1, le=50)
    categories: list[str] = Field(default_factory=list)
    difficulty_min: int = Field(default=1, ge=1, le=5)
    difficulty_max: int = Field(default=5, ge=1, le=5)
    timed_seconds: int | None = Field(default=None, ge=15, le=3600)
    letters: list[str] = Field(default_factory=list)
    include_new: bool = True
    include_reviewed: bool = True


class ChallengeOption(BaseModel):
    id: str
    label: str


class ChallengeDefinition(BaseModel):
    key: str
    mode: CompetitiveMode
    title: str
    prompt: str
    category: str
    difficulty: int
    payload: dict[str, list[ChallengeOption]]
    solution: list[str] | dict[str, str]
    explanation: str


class QuestionView(BaseModel):
    kind: Literal["knowledge", "challenge"]
    key: str
    prompt: str
    title: str
    category: str
    difficulty: int
    position: int
    total: int
    round_number: int
    letter: str | None = None
    letter_rule: Literal["starts_with", "contains"] | None = None
    payload: dict[str, list[ChallengeOption]] | None = None


class CompetitiveState(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: str
    mode: CompetitiveMode
    status: SessionStatus
    started_at: datetime
    updated_at: datetime
    finished_at: datetime | None
    current_index: int
    round_number: int
    total: int
    passed: int
    elapsed_ms: int
    remaining_ms: int | None
    score: int
    correct_count: int
    incorrect_count: int
    partial_count: int
    secure_count: int
    fragile_count: int
    unknown_count: int
    question: QuestionView | None


class CompetitiveAnswer(BaseModel):
    answer: str | list[str] | dict[str, str] = ""
    confidence: int | None = Field(default=None, ge=1, le=5)
    response_time_ms: int = Field(default=0, ge=0, le=3_600_000)
    doubtful: bool = False
    recognition_only: bool = False


class CompetitivePass(BaseModel):
    response_time_ms: int = Field(default=0, ge=0, le=3_600_000)


class ResultSource(BaseModel):
    provider: str
    title: str
    url: str


class CompetitiveAnswerResult(BaseModel):
    classification: EvaluationClassification
    cognitive_outcome: CognitiveOutcome
    correct: bool
    reason: str
    canonical_answer: str | list[str] | dict[str, str]
    explanation: str
    sources: list[ResultSource] = Field(default_factory=list)
    score_delta: int
    next_state: CompetitiveState


class CategoryReport(BaseModel):
    category: str
    attempts: int
    secure: int
    fragile: int
    unknown: int
    accuracy: float


class CompetitiveReport(BaseModel):
    session: CompetitiveState
    attempts: int
    secure: int
    fragile: int
    late_recall: int
    confusion: int
    recognition_without_recall: int
    total_unknown: int
    average_response_ms: int
    categories: list[CategoryReport]


class CompetitiveAnalytics(BaseModel):
    total_sessions: int
    completed_sessions: int
    total_attempts: int
    secure_rate: float
    fragile_rate: float
    unknown_rate: float
    average_response_ms: int
    frequent_confusions: list[dict[str, str | int]]
