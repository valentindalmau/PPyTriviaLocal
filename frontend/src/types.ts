export type ItemStatus =
  | "draft"
  | "needs_review"
  | "verified"
  | "rejected"
  | "archived";
export type ItemKind =
  | "vocabulary"
  | "fact"
  | "question"
  | "person"
  | "place"
  | "date"
  | "work"
  | "concept";
export type Classification =
  | "correct"
  | "correct_fragile"
  | "partial"
  | "incorrect"
  | "skipped";
export type Rating = "again" | "hard" | "good" | "easy";

export interface Alias {
  id: string;
  alias: string;
  normalized_alias: string;
  is_preferred: boolean;
}

export interface Source {
  id: string;
  provider: string;
  url: string;
  title: string;
  external_id: string | null;
  license: string | null;
  retrieved_at: string;
  language: string;
  verification_notes: string | null;
  is_primary: boolean;
}

export interface Card {
  id: string;
  knowledge_item_id: string;
  card_type: string;
  front: string;
  back: string;
  active: boolean;
  due_at: string;
  last_reviewed_at: string | null;
}

export interface KnowledgeItem {
  id: string;
  kind: ItemKind;
  language: string;
  title: string;
  prompt: string;
  canonical_answer: string;
  explanation: string;
  category: string;
  subcategory: string | null;
  difficulty: number;
  status: ItemStatus;
  verification_level: string;
  normalized_answer: string;
  canonical_entity_id: string | null;
  volatile: boolean;
  valid_as_of: string | null;
  created_at: string;
  updated_at: string;
  aliases: Alias[];
  sources: Source[];
  cards: Card[];
  vocabulary: unknown | null;
}

export interface ItemList {
  items: KnowledgeItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface DueCard extends Card {
  item: KnowledgeItem;
}

export interface Dashboard {
  due_cards: number;
  total_items: number;
  verified_items: number;
  new_cards: number;
  reviewed_today: number;
  accuracy_30d: number;
  safe_accuracy_30d: number;
  partial_30d: number;
  average_response_ms_30d: number;
  category_performance: Array<{
    category: string;
    attempts: number;
    correct: number;
    accuracy: number;
  }>;
}

export interface Evaluation {
  classification: Classification;
  normalized_answer: string;
  matched_value: string | null;
  distance: number | null;
  reason: string;
  suggested_rating: Rating;
}

export interface ImportResult {
  created: number;
  skipped: number;
  errors: string[];
}

export interface Backup {
  id: string;
  filename: string;
  created_at: string;
  size_bytes: number;
}

export interface StudySettings {
  desired_retention: number;
  ignore_accents: boolean;
  ollama_chat_model: string | null;
  ollama_embedding_model: string | null;
  volatile_max_age_days: number;
}

export interface QualityItem {
  id: string;
  title: string;
  prompt: string;
  canonical_answer: string;
  category: string;
  difficulty: number;
  kind: ItemKind;
  volatile: boolean;
  valid_as_of: string | null;
}

export interface DuplicatePair {
  first: QualityItem;
  second: QualityItem;
  signals: Array<{ reason: string; score: number }>;
  best_score: number;
}

export interface QualityOverview {
  estimated_retention: number;
  mastered_words: number;
  forgotten_items: number;
  stale_volatile: QualityItem[];
  weak_categories: Array<{
    category: string;
    attempts: number;
    accuracy: number;
    secure_rate: number;
    priority: number;
  }>;
  difficulty_performance: Array<{
    difficulty: number;
    attempts: number;
    accuracy: number;
    secure_rate: number;
  }>;
  weekly_performance: Array<{
    week: string;
    attempts: number;
    accuracy: number;
    secure_rate: number;
  }>;
  recommendations: Array<{
    kind: string;
    title: string;
    reason: string;
    item_id: string | null;
    category: string | null;
    priority: number;
  }>;
  relation_count: number;
  duplicate_count: number;
}

export interface KnowledgeRelation {
  id: string;
  source_item_id: string;
  source_title: string;
  target_item_id: string;
  target_title: string;
  relation_type: string;
}

export interface ReviewHistoryEntry {
  id: string;
  card_id: string;
  reviewed_at: string;
  rating: string;
  classification: string;
  was_correct: boolean;
  was_partial: boolean;
  was_doubtful: boolean;
  was_late_recall: boolean;
  response_time_ms: number;
  user_answer: string;
}

export interface StudySession {
  id: string;
  session_type: string;
  started_at: string;
  finished_at: string | null;
  configuration: Record<string, string | number | boolean>;
  question_count: number;
  correct_count: number;
  incorrect_count: number;
  partial_count: number;
  duration_ms: number;
  categories: string[];
  difficulty: number | null;
}

export type CompetitiveMode =
  | "trivia"
  | "diagnostic"
  | "rosco"
  | "chronology"
  | "association"
  | "contrast";

export type CognitiveOutcome =
  | "secure"
  | "fragile"
  | "late_recall"
  | "confusion"
  | "recognition_without_recall"
  | "total_unknown";

export interface ChallengeOption {
  id: string;
  label: string;
}

export interface CompetitiveQuestion {
  kind: "knowledge" | "challenge";
  key: string;
  prompt: string;
  title: string;
  category: string;
  difficulty: number;
  position: number;
  total: number;
  round_number: number;
  letter: string | null;
  letter_rule: "starts_with" | "contains" | null;
  payload: Record<string, ChallengeOption[]> | null;
}

export interface CompetitiveState {
  id: string;
  mode: CompetitiveMode;
  status: "active" | "paused" | "completed" | "expired";
  started_at: string;
  updated_at: string;
  finished_at: string | null;
  current_index: number;
  round_number: number;
  total: number;
  passed: number;
  elapsed_ms: number;
  remaining_ms: number | null;
  score: number;
  correct_count: number;
  incorrect_count: number;
  partial_count: number;
  secure_count: number;
  fragile_count: number;
  unknown_count: number;
  question: CompetitiveQuestion | null;
}

export interface CompetitiveAnswerResult {
  classification: Classification;
  cognitive_outcome: CognitiveOutcome;
  correct: boolean;
  reason: string;
  canonical_answer: string | string[] | Record<string, string>;
  explanation: string;
  sources: Array<{ provider: string; title: string; url: string }>;
  score_delta: number;
  next_state: CompetitiveState;
}

export interface CategoryReport {
  category: string;
  attempts: number;
  secure: number;
  fragile: number;
  unknown: number;
  accuracy: number;
}

export interface CompetitiveReport {
  session: CompetitiveState;
  attempts: number;
  secure: number;
  fragile: number;
  late_recall: number;
  confusion: number;
  recognition_without_recall: number;
  total_unknown: number;
  average_response_ms: number;
  categories: CategoryReport[];
}

export interface CompetitiveAnalytics {
  total_sessions: number;
  completed_sessions: number;
  total_attempts: number;
  secure_rate: number;
  fragile_rate: number;
  unknown_rate: number;
  average_response_ms: number;
  frequent_confusions: Array<{ title: string; count: number }>;
}

export type GenerationProvider =
  | "wikidata"
  | "wikipedia"
  | "wiktionary"
  | "open_trivia_db"
  | "ollama"
  | "manual";

export interface GenerationSpec {
  content_types: string[];
  categories: string[];
  difficulty_min: number;
  difficulty_max: number;
  count: number;
  language: string;
  argentina_bias: number;
  technology_bias: number;
  exclude_mastered: boolean;
  require_sources: boolean;
  query: string;
}

export interface OllamaModel {
  name: string;
  size: number | null;
  parameter_size: string | null;
  quantization_level: string | null;
}

export interface OllamaStatus {
  available: boolean;
  base_url: string;
  models: OllamaModel[];
  error: string | null;
}

export interface SourceCapabilities {
  providers: GenerationProvider[];
  wikidata_templates: string[];
  manual_references: Array<{ name: string; url: string }>;
  ollama: OllamaStatus;
}

export interface DuplicateMatch {
  item_id: string;
  title: string;
  reason: string;
  score: number;
}

export interface GeneratedCandidate {
  id: string;
  generation_request_id: string;
  source_provider: string;
  kind: ItemKind;
  language: string;
  title: string;
  prompt: string;
  canonical_answer: string;
  explanation: string;
  category: string;
  subcategory: string | null;
  difficulty: number;
  status: "needs_review" | "approved" | "rejected";
  verification_level: string;
  aliases: Array<{ alias: string; is_preferred: boolean }>;
  sources: Array<{
    provider: string;
    url: string;
    title: string;
    external_id?: string | null;
    license?: string | null;
  }>;
  vocabulary: Record<string, unknown> | null;
  canonical_entity_id: string | null;
  volatile: boolean;
  valid_as_of: string | null;
  generated_by_llm: boolean;
  translated: boolean;
  duplicate_candidates: DuplicateMatch[];
  created_at: string;
  reviewed_at: string | null;
  promoted_item_id: string | null;
}

export interface GenerationRequest {
  id: string;
  original_text: string;
  spec: Record<string, unknown>;
  provider: string;
  status: "parsed" | "running" | "completed" | "failed";
  requested_count: number;
  generated_count: number;
  errors: string[];
  model_name: string | null;
  created_at: string;
  updated_at: string;
  finished_at: string | null;
  candidates: GeneratedCandidate[];
}

export interface CandidateList {
  items: GeneratedCandidate[];
  total: number;
  needs_review: number;
}
