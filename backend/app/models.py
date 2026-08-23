from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_uuid() -> str:
    return str(uuid.uuid4())


class ItemKind(StrEnum):
    vocabulary = "vocabulary"
    fact = "fact"
    question = "question"
    person = "person"
    place = "place"
    date = "date"
    work = "work"
    concept = "concept"


class ItemStatus(StrEnum):
    draft = "draft"
    needs_review = "needs_review"
    verified = "verified"
    rejected = "rejected"
    archived = "archived"


class VerificationLevel(StrEnum):
    unverified = "unverified"
    single_source = "single_source"
    multiple_sources = "multiple_sources"
    manual = "manual"


class CardType(StrEnum):
    direct = "direct"
    reverse = "reverse"
    contrast = "contrast"
    cloze = "cloze"
    rosco = "rosco"
    chronology = "chronology"


class ReviewRating(StrEnum):
    again = "again"
    hard = "hard"
    good = "good"
    easy = "easy"


class EvaluationClassification(StrEnum):
    correct = "correct"
    correct_fragile = "correct_fragile"
    partial = "partial"
    incorrect = "incorrect"
    skipped = "skipped"


class SessionStatus(StrEnum):
    active = "active"
    paused = "paused"
    completed = "completed"
    expired = "expired"


class DictionaryDatasetStatus(StrEnum):
    importing = "importing"
    validating = "validating"
    ready = "ready"
    incomplete = "incomplete"
    failed = "failed"
    superseded = "superseded"


class CognitiveOutcome(StrEnum):
    secure = "secure"
    fragile = "fragile"
    late_recall = "late_recall"
    confusion = "confusion"
    recognition_without_recall = "recognition_without_recall"
    total_unknown = "total_unknown"


class CompetitiveMode(StrEnum):
    trivia = "trivia"
    diagnostic = "diagnostic"
    rosco = "rosco"
    chronology = "chronology"
    association = "association"
    contrast = "contrast"


class GenerationStatus(StrEnum):
    parsed = "parsed"
    running = "running"
    completed = "completed"
    failed = "failed"


class CandidateStatus(StrEnum):
    needs_review = "needs_review"
    approved = "approved"
    rejected = "rejected"


class DuplicateAction(StrEnum):
    keep_both = "keep_both"
    merged = "merged"
    discarded = "discarded"
    contrast = "contrast"


item_tags = Table(
    "item_tags",
    Base.metadata,
    Column("knowledge_item_id", ForeignKey("knowledge_items.id", ondelete="CASCADE")),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE")),
    UniqueConstraint("knowledge_item_id", "tag_id"),
)


class KnowledgeItem(Base):
    __tablename__ = "knowledge_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    kind: Mapped[ItemKind] = mapped_column(String(24))
    language: Mapped[str] = mapped_column(String(12), default="es")
    title: Mapped[str] = mapped_column(String(240))
    prompt: Mapped[str] = mapped_column(Text)
    canonical_answer: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(100), index=True)
    subcategory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    difficulty: Mapped[int] = mapped_column(Integer, default=3)
    status: Mapped[ItemStatus] = mapped_column(String(24), index=True)
    verification_level: Mapped[VerificationLevel] = mapped_column(String(24))
    normalized_answer: Mapped[str] = mapped_column(Text, index=True)
    canonical_entity_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    volatile: Mapped[bool] = mapped_column(Boolean, default=False)
    valid_as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    vocabulary: Mapped[VocabularyDetails | None] = relationship(
        back_populates="item", cascade="all, delete-orphan", uselist=False
    )
    aliases: Mapped[list[AnswerAlias]] = relationship(
        back_populates="item", cascade="all, delete-orphan"
    )
    sources: Mapped[list[SourceReference]] = relationship(
        back_populates="item", cascade="all, delete-orphan"
    )
    cards: Mapped[list[Card]] = relationship(
        back_populates="item", cascade="all, delete-orphan"
    )
    tags: Mapped[list[Tag]] = relationship(secondary=item_tags, back_populates="items")


class VocabularyDetails(Base):
    __tablename__ = "vocabulary_details"

    knowledge_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), primary_key=True
    )
    word: Mapped[str] = mapped_column(String(240))
    part_of_speech: Mapped[str | None] = mapped_column(String(80))
    definition: Mapped[str] = mapped_column(Text)
    secondary_meanings: Mapped[list[str]] = mapped_column(JSON, default=list)
    etymology: Mapped[str | None] = mapped_column(Text)
    usage_example: Mapped[str | None] = mapped_column(Text)
    synonyms: Mapped[list[str]] = mapped_column(JSON, default=list)
    antonyms: Mapped[list[str]] = mapped_column(JSON, default=list)
    confusable_words: Mapped[list[str]] = mapped_column(JSON, default=list)
    semantic_family: Mapped[list[str]] = mapped_column(JSON, default=list)
    rosco_hint: Mapped[str | None] = mapped_column(Text)
    starts_with_letter: Mapped[str | None] = mapped_column(String(2))
    contains_letter: Mapped[str | None] = mapped_column(String(2))
    item: Mapped[KnowledgeItem] = relationship(back_populates="vocabulary")


class AnswerAlias(Base):
    __tablename__ = "answer_aliases"
    __table_args__ = (UniqueConstraint("knowledge_item_id", "normalized_alias"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    knowledge_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(240))
    normalized_alias: Mapped[str] = mapped_column(String(240))
    is_preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    item: Mapped[KnowledgeItem] = relationship(back_populates="aliases")


class SourceReference(Base):
    __tablename__ = "source_references"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    knowledge_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(80))
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(300))
    external_id: Mapped[str | None] = mapped_column(String(120))
    license: Mapped[str | None] = mapped_column(String(120))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    language: Mapped[str] = mapped_column(String(12), default="es")
    verification_notes: Mapped[str | None] = mapped_column(Text)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    item: Mapped[KnowledgeItem] = relationship(back_populates="sources")


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    items: Mapped[list[KnowledgeItem]] = relationship(
        secondary=item_tags, back_populates="tags"
    )


class KnowledgeRelation(Base):
    __tablename__ = "knowledge_relations"
    __table_args__ = (
        UniqueConstraint("source_item_id", "target_item_id", "relation_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    source_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    target_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    relation_type: Mapped[str] = mapped_column(String(60))


class Card(Base):
    __tablename__ = "cards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    knowledge_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    card_type: Mapped[CardType] = mapped_column(String(24), default=CardType.direct)
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    fsrs_state: Mapped[str] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    item: Mapped[KnowledgeItem] = relationship(back_populates="cards")
    review_logs: Mapped[list[ReviewLog]] = relationship(
        back_populates="card", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_cards_due_active", "active", "due_at"),)


class StudySession(Base):
    __tablename__ = "study_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_type: Mapped[str] = mapped_column(String(40), default="daily_review")
    status: Mapped[SessionStatus] = mapped_column(
        String(20), default=SessionStatus.active, index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    configuration: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    item_order: Mapped[list[str]] = mapped_column(JSON, default=list)
    pass_queue: Mapped[list[str]] = mapped_column(JSON, default=list)
    current_index: Mapped[int] = mapped_column(Integer, default=0)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    time_limit_ms: Mapped[int | None] = mapped_column(Integer)
    elapsed_ms: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[int] = mapped_column(Integer, default=0)
    question_count: Mapped[int] = mapped_column(Integer, default=0)
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0)
    partial_count: Mapped[int] = mapped_column(Integer, default=0)
    secure_count: Mapped[int] = mapped_column(Integer, default=0)
    fragile_count: Mapped[int] = mapped_column(Integer, default=0)
    unknown_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    categories: Mapped[list[str]] = mapped_column(JSON, default=list)
    difficulty: Mapped[int | None] = mapped_column(Integer)
    review_logs: Mapped[list[ReviewLog]] = relationship(back_populates="session")
    game_attempts: Mapped[list[GameAttempt]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ReviewLog(Base):
    __tablename__ = "review_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    card_id: Mapped[str] = mapped_column(
        ForeignKey("cards.id", ondelete="CASCADE"), index=True
    )
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    rating: Mapped[ReviewRating] = mapped_column(String(16))
    was_correct: Mapped[bool] = mapped_column(Boolean)
    was_partial: Mapped[bool] = mapped_column(Boolean, default=False)
    was_doubtful: Mapped[bool] = mapped_column(Boolean, default=False)
    was_late_recall: Mapped[bool] = mapped_column(Boolean, default=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    user_answer: Mapped[str] = mapped_column(Text, default="")
    normalized_user_answer: Mapped[str] = mapped_column(Text, default="")
    classification: Mapped[EvaluationClassification] = mapped_column(String(24))
    evaluation_method: Mapped[str] = mapped_column(String(40), default="rule_based")
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("study_sessions.id", ondelete="SET NULL"), nullable=True
    )
    fsrs_log: Mapped[str | None] = mapped_column(Text)
    card: Mapped[Card] = relationship(back_populates="review_logs")
    session: Mapped[StudySession | None] = relationship(back_populates="review_logs")


class GameAttempt(Base):
    __tablename__ = "game_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("study_sessions.id", ondelete="CASCADE"), index=True
    )
    knowledge_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="SET NULL"), nullable=True, index=True
    )
    challenge_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sequence: Mapped[int] = mapped_column(Integer)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    prompt_snapshot: Mapped[str] = mapped_column(Text)
    user_answer: Mapped[str] = mapped_column(Text, default="")
    normalized_user_answer: Mapped[str] = mapped_column(Text, default="")
    classification: Mapped[EvaluationClassification] = mapped_column(String(24))
    cognitive_outcome: Mapped[CognitiveOutcome] = mapped_column(String(40), index=True)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    session: Mapped[StudySession] = relationship(back_populates="game_attempts")
    item: Mapped[KnowledgeItem | None] = relationship()


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class GenerationRequest(Base):
    __tablename__ = "generation_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    original_text: Mapped[str] = mapped_column(Text)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    provider: Mapped[str] = mapped_column(String(40), default="manual")
    status: Mapped[GenerationStatus] = mapped_column(
        String(20), default=GenerationStatus.parsed, index=True
    )
    requested_count: Mapped[int] = mapped_column(Integer, default=10)
    generated_count: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list[str]] = mapped_column(JSON, default=list)
    model_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    candidates: Mapped[list[GeneratedCandidate]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )


class GeneratedCandidate(Base):
    __tablename__ = "generated_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    generation_request_id: Mapped[str] = mapped_column(
        ForeignKey("generation_requests.id", ondelete="CASCADE"), index=True
    )
    source_provider: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[ItemKind] = mapped_column(String(24))
    language: Mapped[str] = mapped_column(String(12), default="es")
    title: Mapped[str] = mapped_column(String(240))
    prompt: Mapped[str] = mapped_column(Text)
    canonical_answer: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(100), index=True)
    subcategory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    difficulty: Mapped[int] = mapped_column(Integer, default=3)
    status: Mapped[CandidateStatus] = mapped_column(
        String(24), default=CandidateStatus.needs_review, index=True
    )
    verification_level: Mapped[VerificationLevel] = mapped_column(
        String(24), default=VerificationLevel.unverified
    )
    aliases: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    vocabulary: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    canonical_entity_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True
    )
    volatile: Mapped[bool] = mapped_column(Boolean, default=False)
    valid_as_of: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    generated_by_llm: Mapped[bool] = mapped_column(Boolean, default=False)
    translated: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate_candidates: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    promoted_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="SET NULL"), nullable=True
    )

    request: Mapped[GenerationRequest] = relationship(back_populates="candidates")
    promoted_item: Mapped[KnowledgeItem | None] = relationship()


class SourceCache(Base):
    __tablename__ = "source_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class DuplicateResolution(Base):
    __tablename__ = "duplicate_resolutions"
    __table_args__ = (
        UniqueConstraint("primary_item_id", "secondary_item_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    primary_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    secondary_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), index=True
    )
    action: Mapped[DuplicateAction] = mapped_column(String(24), index=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    primary_item: Mapped[KnowledgeItem] = relationship(
        foreign_keys=[primary_item_id]
    )
    secondary_item: Mapped[KnowledgeItem] = relationship(
        foreign_keys=[secondary_item_id]
    )


class ItemEmbedding(Base):
    __tablename__ = "item_embeddings"

    knowledge_item_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_items.id", ondelete="CASCADE"), primary_key=True
    )
    model_name: Mapped[str] = mapped_column(String(160))
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    vector: Mapped[list[float]] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    item: Mapped[KnowledgeItem] = relationship()


class DictionaryDataset(Base):
    __tablename__ = "dictionary_datasets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    provider: Mapped[str] = mapped_column(String(80))
    edition: Mapped[str] = mapped_column(String(40))
    release: Mapped[str] = mapped_column(String(80))
    snapshot_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expected_entry_count: Mapped[int] = mapped_column(Integer, default=0)
    actual_entry_count: Mapped[int] = mapped_column(Integer, default=0)
    actual_sense_count: Mapped[int] = mapped_column(Integer, default=0)
    source_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    parser_version: Mapped[str] = mapped_column(String(40), default="1")
    license_notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[DictionaryDatasetStatus] = mapped_column(String(20), default="importing", index=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    entries: Mapped[list[DictionaryEntry]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class DictionaryEntry(Base):
    __tablename__ = "dictionary_entries"
    __table_args__ = (UniqueConstraint("dataset_id", "external_id"), Index("ix_dictionary_entry_lemma", "dataset_id", "normalized_lemma"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("dictionary_datasets.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    lemma: Mapped[str] = mapped_column(String(240))
    normalized_lemma: Mapped[str] = mapped_column(String(240), index=True)
    display_headword: Mapped[str] = mapped_column(String(240))
    homograph_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    part_of_speech: Mapped[str | None] = mapped_column(String(120), nullable=True)
    etymology: Mapped[str | None] = mapped_column(Text, nullable=True)
    variants: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_order: Mapped[int] = mapped_column(Integer, default=0)
    raw_cache_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    dataset: Mapped[DictionaryDataset] = relationship(back_populates="entries")
    senses: Mapped[list[DictionarySense]] = relationship(back_populates="entry", cascade="all, delete-orphan", order_by="DictionarySense.source_order")


class DictionarySense(Base):
    __tablename__ = "dictionary_senses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    entry_id: Mapped[str] = mapped_column(ForeignKey("dictionary_entries.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    sense_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    parent_sense_id: Mapped[str | None] = mapped_column(ForeignKey("dictionary_senses.id"), nullable=True)
    definition: Mapped[str] = mapped_column(Text)
    display_definition: Mapped[str] = mapped_column(Text)
    part_of_speech: Mapped[str | None] = mapped_column(String(120), nullable=True)
    usage_labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    geographic_labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    domain_labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    examples: Mapped[list[str]] = mapped_column(JSON, default=list)
    cross_references: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_order: Mapped[int] = mapped_column(Integer, default=0)
    is_complex_form: Mapped[bool] = mapped_column(Boolean, default=False)
    complex_form: Mapped[str | None] = mapped_column(String(240), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    entry: Mapped[DictionaryEntry] = relationship(back_populates="senses")


class DictionaryEntryProgress(Base):
    __tablename__ = "dictionary_entry_progress"
    entry_id: Mapped[str] = mapped_column(ForeignKey("dictionary_entries.id", ondelete="CASCADE"), primary_key=True)
    study_exposures: Mapped[int] = mapped_column(Integer, default=0)
    simple_correct: Mapped[int] = mapped_column(Integer, default=0)
    simple_correct_days: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(24), default="no_visto", index=True)
    last_studied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DictionarySenseProgress(Base):
    __tablename__ = "dictionary_sense_progress"
    sense_id: Mapped[str] = mapped_column(ForeignKey("dictionary_senses.id", ondelete="CASCADE"), primary_key=True)
    presented: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    pending_relearning: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    last_answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fsrs_state: Mapped[str] = mapped_column(Text, default="new")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
