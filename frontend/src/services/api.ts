import type {
  AvailableDatabase,
  DatabaseSchema,
  EvaluationRun,
  NLPRunResponse,
  PlanAdvisory,
  QueryHistoryItem,
  QueryPlanStep,
  SavedQueryItem,
  SystemStatus,
  ValidationResult,
  VocabularyEntry,
  VocabularyStats,
} from '../types/bridge';

const API_BASE = '/api';
const ADMIN_TOKEN_STORAGE_KEY = 'bridge_admin_token';

export function getAdminToken(): string {
  try {
    return sessionStorage.getItem(ADMIN_TOKEN_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function setAdminToken(token: string): void {
  try {
    const cleaned = token.trim();
    if (cleaned) {
      sessionStorage.setItem(ADMIN_TOKEN_STORAGE_KEY, cleaned);
    } else {
      sessionStorage.removeItem(ADMIN_TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const adminToken = getAdminToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(adminToken ? { 'X-Bridge-Admin-Token': adminToken } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      if (typeof errBody.detail === 'string') {
        message = errBody.detail;
      } else if (errBody.detail?.message) {
        message = errBody.detail.errors?.length
          ? `${errBody.detail.message}: ${errBody.detail.errors.join('; ')}`
          : errBody.detail.message;
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getSystemStatus: () => request<SystemStatus>('/system/status'),
  getHealth: () => request<{ status: string; database_connected: boolean; active_database: string | null }>('/health'),

  // Database
  getDatabaseInfo: () =>
    request<{
      connected: boolean;
      active_database: string | null;
      table_count: number;
      total_records: number;
      available_databases: AvailableDatabase[];
    }>('/database'),
  connectDatabase: (path: string) =>
    request<{ connected: boolean; schema: DatabaseSchema }>('/database/connect', {
      method: 'POST',
      body: JSON.stringify({ path }),
    }),
  disconnectDatabase: () =>
    request<{ connected: boolean; active_database: null }>('/database/disconnect', {
      method: 'POST',
    }),
  uploadDatabase: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const adminToken = getAdminToken();
    const res = await fetch(`${API_BASE}/database/upload`, {
      method: 'POST',
      headers: adminToken ? { 'X-Bridge-Admin-Token': adminToken } : undefined,
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail || 'Upload failed');
    }
    return res.json() as Promise<{ uploaded: boolean; connected: boolean; schema: DatabaseSchema }>;
  },
  getSchema: () => request<DatabaseSchema>('/schema'),
  getTableRecords: (tableName: string, limit = 50, offset = 0) =>
    request<{
      table: string;
      columns: string[];
      rows: Array<Record<string, unknown>>;
      total_rows: number;
      limit: number;
      offset: number;
    }>(`/database/tables/${encodeURIComponent(tableName)}/records?limit=${limit}&offset=${offset}`),

  // NLP & Queries
  interpretNL: (query: string, limit?: number) =>
    request<NLPRunResponse>('/nlp/process', {
      method: 'POST',
      body: JSON.stringify({ query, limit }),
    }),
  runNLPipeline: (query: string, limit?: number) =>
    request<NLPRunResponse>('/query/run-nl', {
      method: 'POST',
      body: JSON.stringify({ query, limit }),
    }),
  tokenizeNL: (query: string) =>
    request<{
      original: string;
      normalized: string;
      spelling_corrections: Record<string, string>;
      dates_found: string[];
      quoted_literals: string[];
      tokens: Array<{ index: number; text: string; lower: string; lemma: string; token_type: string }>;
    }>('/nlp/tokenize', {
      method: 'POST',
      body: JSON.stringify({ query }),
    }),
  matchNL: (query: string) =>
    request<{
      normalized: string;
      matches: Array<Record<string, unknown>>;
      unrecognized_tokens: Array<{ text: string }>;
    }>('/nlp/match', {
      method: 'POST',
      body: JSON.stringify({ query }),
    }),
  validateSQL: (sql: string) =>
    request<ValidationResult>('/query/validate', {
      method: 'POST',
      body: JSON.stringify({ sql }),
    }),
  executeSQL: (sql: string, params: unknown[] = [], naturalLanguage?: string) =>
    request<{
      validation: ValidationResult;
      validation_time_ms: number;
      columns: string[];
      rows: Array<Record<string, unknown>>;
      row_count: number;
      execution_time_ms: number;
      query_plan: QueryPlanStep[];
      advisories: PlanAdvisory[];
    }>('/query/execute', {
      method: 'POST',
      body: JSON.stringify({ sql, params, natural_language: naturalLanguage }),
    }),
  analyseSQL: (sql: string) =>
    request<{
      sql: string;
      validation: ValidationResult;
      query_plan: QueryPlanStep[];
      advisories: PlanAdvisory[];
    }>('/query/analyse', {
      method: 'POST',
      body: JSON.stringify({ sql }),
    }),

  // Vocabulary
  listVocabulary: (search?: string, category?: string) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (category && category !== 'All') params.set('category', category);
    const qs = params.toString();
    return request<{ entries: VocabularyEntry[]; stats: VocabularyStats }>(`/vocabulary${qs ? `?${qs}` : ''}`);
  },
  createVocabulary: (payload: Partial<VocabularyEntry>) =>
    request<{ entry: VocabularyEntry; total_entries: number }>('/vocabulary', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateVocabulary: (id: number, payload: Partial<VocabularyEntry>) =>
    request<{ entry: VocabularyEntry; total_entries: number }>(`/vocabulary/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteVocabulary: (id: number) =>
    request<{ deleted: boolean; total_entries: number }>(`/vocabulary/${id}`, {
      method: 'DELETE',
    }),
  testVocabulary: (sentence: string) =>
    request<{
      original: string;
      normalized: string;
      recognized_words: Array<Record<string, unknown>>;
      recognized_phrases: Array<Record<string, unknown>>;
      all_matches: Array<Record<string, unknown>>;
      canonical_operations: string[];
      unrecognized_words: string[];
      schema_matches: Array<Record<string, unknown>>;
    }>('/vocabulary/test', {
      method: 'POST',
      body: JSON.stringify({ sentence }),
    }),
  importVocabulary: (entries: Array<Record<string, unknown>>, overwrite = false) =>
    request<{ inserted: number; updated: number; skipped: number; total_entries: number }>('/vocabulary/import', {
      method: 'POST',
      body: JSON.stringify({ entries, overwrite }),
    }),
  exportVocabulary: () => request<{ count: number; entries: VocabularyEntry[] }>('/vocabulary/export'),

  // History & Saved Queries
  getHistory: (search?: string, status?: string) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (status && status !== 'all') params.set('status', status);
    const qs = params.toString();
    return request<{ history: QueryHistoryItem[]; stats: Record<string, unknown> }>(`/query/history${qs ? `?${qs}` : ''}`);
  },
  clearHistory: () => request<{ cleared: number }>('/query/history', { method: 'DELETE' }),
  listSavedQueries: () => request<{ saved_queries: SavedQueryItem[] }>('/query/saved'),
  createSavedQuery: (payload: {
    title: string;
    description: string;
    category: string;
    natural_language: string;
    sql_query: string;
  }) =>
    request<{ saved_query: SavedQueryItem }>('/query/saved', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateSavedQuery: (id: number, payload: Partial<SavedQueryItem>) =>
    request<{ saved_query: SavedQueryItem }>(`/query/saved/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteSavedQuery: (id: number) =>
    request<{ deleted: boolean }>(`/query/saved/${id}`, {
      method: 'DELETE',
    }),

  // Settings, Performance, Evaluation
  getSettings: () => request<{ settings: Record<string, string> }>('/settings'),
  updateSettings: (payload: Record<string, number | boolean>) =>
    request<{ settings: Record<string, string> }>('/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  getPerformance: () =>
    request<{
      summary: Record<string, unknown>;
      stage_averages: Record<string, number>;
      recent_measurements: Array<{
        id: number;
        query: string;
        nlp_ms: number;
        execution_ms: number;
        total_ms: number;
        status: string;
        rows: number;
        created_at: string;
      }>;
    }>('/performance'),
  getEvaluation: () =>
    request<{
      cases: Array<{
        test_id: string;
        category: string;
        natural_language: string;
        expected_intent: string;
        expected_tables: string[];
        expected_columns: string[];
        reference_sql: string;
        expect_executable: boolean;
      }>;
      total_cases: number;
      latest_run: EvaluationRun | null;
      evaluated: boolean;
    }>('/evaluation'),
  runEvaluation: (testIds?: string[]) =>
    request<{ evaluated: boolean; run: EvaluationRun }>('/evaluation/run', {
      method: 'POST',
      body: JSON.stringify({ test_ids: testIds ?? null }),
    }),
};
