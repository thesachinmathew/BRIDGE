export interface SystemStatus {
  backend_status: string;
  nlp_engine_status: string;
  nlp_engine_name: string;
  nlp_engine_version: string;
  database_connected: boolean;
  active_database: string | null;
  active_database_path: string | null;
  table_count: number;
  total_records: number;
  relationship_count: number;
  vocabulary_status: string;
  vocabulary_count: number;
  vocabulary_stats: VocabularyStats;
  query_stats: QueryStats;
  supported_operations: string[];
  suggested_queries: Array<{ label: string; query: string }>;
  settings: Record<string, string>;
  deployment?: {
    is_vercel: boolean;
    demo_readonly: boolean;
    admin_auth_required: boolean;
    runtime_storage: string;
  };
}

export interface QueryStats {
  total_queries: number;
  successful_queries: number;
  failed_queries: number;
  clarification_queries: number;
  avg_execution_time_ms: number;
  avg_interpretation_time_ms: number;
  most_recent_query: string | null;
  success_rate: number;
}

export interface VocabularyStats {
  total_entries: number;
  phrase_entries: number;
  single_word_entries: number;
  total_synonym_links: number;
  categories: Array<{ category: string; count: number }>;
  operations: Array<{ operation: string; count: number }>;
  available_categories: string[];
}

export interface VocabularyEntry {
  id: number;
  term: string;
  canonical_operation: string;
  category: string;
  synonyms: string[];
  phrase_patterns: string[];
  context_requirements: string;
  priority: number;
  supported_operations: string[];
  entity_categories: string[];
  target_mapping: string;
  is_phrase: boolean;
  is_builtin: boolean;
  created_at: string;
  updated_at: string;
}

export interface ColumnInfo {
  name: string;
  data_type: string;
  notnull: boolean;
  default_value: string | null;
  is_primary_key: boolean;
  is_foreign_key: boolean;
  references_table: string | null;
  references_column: string | null;
}

export interface ForeignKeyInfo {
  from_table: string;
  from_column: string;
  to_table: string;
  to_column: string;
  cardinality?: string;
}

export interface IndexInfo {
  name: string;
  unique: boolean;
  columns: string[];
}

export interface TableSchema {
  name: string;
  row_count: number;
  primary_keys: string[];
  columns: ColumnInfo[];
  foreign_keys: ForeignKeyInfo[];
  indexes: IndexInfo[];
}

export interface DatabaseSchema {
  database_name: string;
  table_count: number;
  total_records: number;
  tables: TableSchema[];
  relationships: ForeignKeyInfo[];
}

export interface AvailableDatabase {
  name: string;
  path: string;
  size_bytes: number;
  table_count: number;
  is_sample: boolean;
  is_active: boolean;
}

export interface NLPToken {
  index: number;
  text: string;
  lower: string;
  lemma: string;
  token_type: string;
  start: number;
  end: number;
}

export interface MatchedVocabItem {
  matched_text: string;
  canonical_operation: string;
  category: string;
  target_mapping: string;
  match_type: string;
  priority: number;
  start_token_idx: number;
  end_token_idx: number;
  confidence: number;
  entry_id: number | null;
}

export interface ConfidenceAssessment {
  overall_score: number;
  components: Record<string, number>;
  requires_clarification: boolean;
  clarification_prompt: string | null;
  ambiguous_terms: string[];
  candidate_mappings: Array<{ label: string; suggested_query: string }>;
  rejection_reason: string | null;
}

export interface ValidationResult {
  valid: boolean;
  sanitized_sql: string;
  statement_type: string;
  errors: string[];
  warnings: string[];
  referenced_tables: string[];
  referenced_columns: string[];
  limit_applied: number | null;
}

export interface ExecutionResult {
  columns: string[];
  rows: Array<Record<string, unknown>>;
  row_count: number;
  execution_time_ms: number;
  error?: string;
}

export interface QueryPlanStep {
  id: number;
  parent: number;
  notused: number;
  detail: string;
}

export interface PlanAdvisory {
  severity: 'good' | 'info' | 'warning';
  title: string;
  detail: string;
}

export interface NLPRunResponse {
  original_input: string;
  normalized_text: string;
  spelling_corrections: Record<string, string>;
  tokens: NLPToken[];
  matched_vocabulary: MatchedVocabItem[];
  unrecognized_terms: string[];
  intent: {
    primary_intent: string;
    operations: string[];
    is_distinct: boolean;
    has_ranking: boolean;
    sort_direction: string | null;
    limit_value: number | null;
    unsafe_detected: boolean;
    unsafe_terms: string[];
    ambiguous_terms: string[];
    confidence: number;
  };
  entities: {
    tables: Array<{ name: string; table_name: string; matched_text: string; source: string; score: number }>;
    columns: Array<{ name: string; table_name: string; column_name: string; matched_text: string; source: string; score: number }>;
    values: Array<{ name: string; table_name: string; column_name: string; matched_text: string; source: string; score: number }>;
  };
  schema_links: {
    primary_table: string | null;
    required_tables: string[];
    joins: Array<{ join_type: string; left_table: string; left_column: string; right_table: string; right_column: string }>;
    selected_columns: string[];
    group_by_columns: string[];
    order_by: Array<{ expr: string; direction: string }>;
    metric_column: string | null;
    confidence: number;
  };
  conditions: Array<{
    target: string;
    operator: string;
    value: unknown;
    value_end: unknown;
    conjunction: string;
    clause: string;
    raw_phrase: string;
  }>;
  structured_query: Record<string, unknown> | null;
  generated_sql: string;
  parameterized_sql: string;
  params: unknown[];
  explanation: string;
  confidence: ConfidenceAssessment;
  timings: Record<string, number>;
  status: 'ready' | 'clarification_required' | 'rejected';
  validation: ValidationResult | null;
  execution?: ExecutionResult | null;
  query_plan?: QueryPlanStep[];
  advisories?: PlanAdvisory[];
}

export interface QueryHistoryItem {
  id: number;
  original_input: string;
  tokenized_sentence: NLPToken[];
  matched_vocabulary: MatchedVocabItem[];
  structured_interpretation: Record<string, unknown>;
  generated_sql: string;
  validation_status: string;
  execution_status: string;
  execution_duration_ms: number;
  nlp_duration_ms: number;
  row_count: number;
  confidence_score: number;
  error_message: string | null;
  database_name: string;
  timings: Record<string, number>;
  created_at: string;
}

export interface SavedQueryItem {
  id: number;
  title: string;
  description: string;
  category: string;
  natural_language: string;
  sql_query: string;
  database_name: string;
  created_at: string;
  updated_at: string;
}

export interface EvaluationCaseResult {
  test_id: string;
  category: string;
  natural_language: string;
  expected_intent: string;
  actual_intent: string;
  expected_tables: string[];
  actual_tables: string[];
  expected_columns: string[];
  reference_sql: string;
  generated_sql: string;
  status: string;
  validation_result: string;
  execution_result: string;
  correct: boolean;
  exact_sql_match: boolean;
  error_category: string | null;
  processing_time_ms: number;
}

export interface EvaluationRun {
  id: number;
  run_at: string;
  database_name: string;
  total_cases: number;
  executed_cases: number;
  metrics: {
    total_cases: number;
    passed_cases: number;
    failed_cases: number;
    query_execution_accuracy: number;
    sql_validity_rate: number;
    intent_recognition_accuracy: number;
    schema_linking_accuracy: number;
    exact_sql_match_rate: number;
    safety_rejection_rate: number;
    avg_processing_time_ms: number;
  };
  results: EvaluationCaseResult[];
}
